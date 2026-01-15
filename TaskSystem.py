import random
import numpy as np
from Partition import Partition


FAKE_ZERO = 0.00000000001

FIXED = 0
EXPO = 1

BASELINE = 1
# Preemptive CE scheduler
CERT_MT = 2
# multiple frames, non-SMT tasks are preemptable
FAIL = 3
RUNTIME = 3

# change this if/when I implement additional preemption models
NUM_PARTITION_ALGS = 1
WORST_FIT = 0
PERIOD_AWARE_WORST = 1

NUM_INNER_COST_MODELS = 1


class TaskSet:
    """
    Define a task system as a set of tasks, each of which includes parameters governing how SMT
    will affect its interactions with other tasks.
    """

    def __init__(self, min_system_util, util_min, util_max, expected_score, slope, prob_harm, degree_harm, score_distro,
                 core_count,
                 period_min, period_count, verbose=False, weakness_threshold = 1, random_seed = None):
        """Creates taskSet made of SmartTasks"""
        if random_seed is not None:
            random.seed(random_seed)
        self.verbose = verbose
        #self.target_util = min_system_util
        self.utilMin = util_min
        self.utilMax = util_max
        self.expected_score = expected_score  # \ mu in dissertation
        self.prob_harm = prob_harm  # h in paper
        self.degree_harm = degree_harm  # r in paper
        self.score_distro = score_distro  # exponential or fixed
        self.m = core_count
        self.total_util = 0
        self.periodMin = period_min
        self.nTotal = 0
        self.slope = slope
        self.partitions = []
        self.weakness_threshold = weakness_threshold
        if prob_harm <= 0 or prob_harm >= 1:
            # making everything harmful has same effect as making nothing harmful.
            self.harm_multiplier = 1
            self.standard_multiplier = 1
        else:
            self.standard_multiplier = 1 / (prob_harm * (degree_harm - 1) + 1)
            self.harm_multiplier = self.standard_multiplier * degree_harm
        self.all_tasks = []

        # create harmonic periods
        self.hyperperiod = period_min * 2 ** (period_count - 1)
        self.periods = []

        for i in range(period_count):
            self.periods.append(period_min * (2 ** i))

        perm_id = 0

        # create tasks, but don't set s_{i:j} values yet
        # tasks are 0-indexed
        while self.total_util < min_system_util:
            # create task
            util = random.random() * (util_max - util_min) + util_min
            # assign baseline_intercept and weakness to be drawn from an exponential distribution
            # with an expected value equal to the parameter expected_score
            baseline_intercept = weakness = np.random.exponential(expected_score)

            if random.random() <= prob_harm:
                harm = 1
            else:
                harm = 0
            period = random.choice(self.periods)
            self.all_tasks.append(SmartTask(util, weakness, harm, period, self.slope, baseline_intercept, perm_id))
            # allow SMT if and only if weakness <=1 and cost with SMT less than the system upper bound
            # Can be overwritten by detailed SMT decision in Partition.py
            upper_cost_bound = self.hyperperiod * util_max *1.5
            median_util = (util_min + util_max) / 2
            q1_util = (median_util + util_min) / 2
            # if I want to use the smt_detailed approach instead
            smt_permitted = True
            '''
            SMT may still be beneficial for weakness > 1 for light-weight tasks.
            '''
            if self.verbose and not smt_permitted:
                print(f"SMT prohibited for task {perm_id} with weakness {weakness} and cost {self.all_tasks[perm_id].cost}.")
            self.all_tasks[perm_id].smt_permitted = smt_permitted
            self.total_util = self.total_util + util
            perm_id = perm_id + 1
            if self.verbose:
                task_i = self.all_tasks[perm_id - 1]
                print(
                    f"task i: {task_i.permID}, solo_cost = {task_i.cost:.2f}, weakness = {task_i.weakness:.2f}")

        self.nTotal = perm_id

        # assign sym values
        # TBD: clean this up
        # right now this is ugly, but I know it works and don't want to mess with it.
        for i in range(0, self.nTotal):
            task_i = self.all_tasks[i]
            # task.symRaw = []
            # task.symAdj = []
            for j in range(0, self.nTotal):
                task_j = self.all_tasks[j]
                if i == j:
                    task_i.symRaw.append(0)
                    task_i.symAdj.append(0)
                    task_i.allCosts.append(task_i.cost)
                else:
                    expected_score_pair = task_i.baseline_intercept + task_i.slope \
                                          * (max(0, ((task_i.cost / task_j.cost) - 1)))
                    if self.score_distro == FIXED:
                        task_i.symRaw.append(expected_score_pair)
                    elif self.score_distro == EXPO:
                        task_i.symRaw.append(np.random.exponential(expected_score_pair))

                    sym_adj = task_i.symRaw[j]
                    thread_cost_i = task_i.cost + sym_adj * min(task_i.cost, task_j.cost)
                    task_i.symAdj.append(sym_adj)
                    task_i.allCosts.append(thread_cost_i)
                    if self.verbose:
                        pass
                        '''
                        print(f"({i}, {j})")
                        print(
                            f"task i: {task_i.permID}, solo_cost = {task_i.cost:.2f}, weakness = {task_i.weakness:.2f}")
                        print(f"task j: {task_j.permID}, solo_cost = {task_j.cost:.2f}")
                        print(f"expected_score_pair = {expected_score_pair:.2f}, pair cost = {thread_cost_i:.2f}")
                        print()
                        '''
        # determine the max cost per task
        for i in range(0, self.nTotal):
            task_i = self.all_tasks[i]
            task_i.max_smt_cost = max(task_i.allCosts)


    def partition_worst_fit(self):
        """
        partition tasks onto cores based on worst-fit utilization.
        Use utilization without SMT.
        """
        for c in range(self.m):
            c = Partition(self.verbose, self.weakness_threshold)
            self.partitions.append(c)

        # sort pairs by util w/0 SMT largest to smallest
        sort_by_util = sorted(self.all_tasks, key=lambda x: x.util, reverse=True)

        # for each task
        for t in sort_by_util:
            if t.permID == 0:
                # we'll deal with the fake task after everything else
                continue
            # ignoring the fake task for now, assign task to the least-full core
            best_core_so_far = -1
            util_on_best = 100
            # find which core the task should go on
            for c in self.partitions:
                new_core_util = c.total_util_no_smt + t.util
                if new_core_util < util_on_best:
                    best_core_so_far = c
                    util_on_best = new_core_util

            # add task to core and update
            best_core_so_far.total_util_no_smt = util_on_best
            best_core_so_far.partition_tasks.append(t)
            if t.period not in best_core_so_far.partition_periods:
                best_core_so_far.partition_periods.append(t.period)
        # end of for t in sort_by_util; all tasks have been assigned to a core


        for c in self.partitions:
            c.set_min_period()
            c.set_hyperperiod()
            c.partition_tasks.append(self.all_tasks[0])
            c.set_max_costs()
            for task in c.partition_tasks:
                # might want to add an smt_permitted check here if I ever do multicore
                pass
            c.fake_task_period = 1
            c.fake_task_cost = 0
            c.max_suspend_time = c.fake_task_period-1
            #c.relative_max_suspend_time = .25

    def testSystem(self):
        success_edf = True
        success_smt = True
        success_smt_no_late = True
        for p in self.partitions:
            p_success_edf, p_success_smt, p_success_smt_no_late = p.test_partition()
            success_edf = success_edf and p_success_edf
            success_smt = success_smt and p_success_smt
        return success_smt



    def printTaskSystem(self):
        print("totalUtil: ", self.total_util)
        for i in range(self.nTotal):
            task = self.all_tasks[i]
            print(i, "period: ", task.period, "cost: ", task.cost, "\nsym_adj :", task.symAdj,
                  "\n otherCosts: ", task.allCosts,
                  "\n max smt cost:", task.max_smt_cost)
            print()


class SmartTask:
    """
    Defines a task in terms of utilization, period, and SMT parameters.
    weakness defines how much a task will be harmed by other tasks.
    harm indicates how much a task can slow down others.
    TBD: more detailed descriptions for weakness and harm.
    """

    # harm: int

    def __init__(self, util, weakness, harm, period, slope, baseline_intercept, permID, smt_permitted = True):
        self.util = float(util)
        self.weakness = weakness
        self.harm = harm
        self.symRaw = []  # will hold s_{i:j} values for all j; may be <0
        self.symAdj = []  # all values >= 0
        self.period = period
        self.cost = period * util
        self.permID = permID
        self.allCosts = []
        self.slope = slope
        self.baseline_intercept = baseline_intercept
        # five lists corresponding to five innerCost models
        self.innerCosts = ([], [], [], [], [])
        self.max_cost_given_core = -1
        self.worst_enemy_on_core = -1
        self.smt_permitted = smt_permitted
        self.tail = None

    def to_string(self, detail=2):
        strSymAdj = str(self.symAdj)
        strAllCosts = str(self.allCosts)
        # return str(str(self.permID) + " " + str(self.util) + " " + strSymAdj)

        if detail == 0:
            return str(str(self.permID) + " T=" + str(self.period) + " C=" + str(self.cost) +
                       " u=" + str(self.util))

        elif detail == 1:
            return str(str(self.permID) + " T=" + str(self.period) + " C=" + str(self.cost) +
                       " u=" + str(self.util) + "\n"
                       + "max cost on core" + str(self.max_cost_given_core)
                       + "\nAll Costs: \n" + strAllCosts)
        else:
            return str(str(self.permID) + " w=" + str(self.weakness) + " h=" + str(self.harm) + "\n" +
                       "u=" + str(self.util) + " T=" + str(self.period) + " C=" + str(self.cost) + "\n" +
                       "Scores: \n" + strSymAdj + "\n" + "Costs: \n" +
                       strAllCosts)

        # every task needs a unique ID that holds across all partitions




def main():
    # def __init__(self, setUtil, utilMin, utilMax, expected_score, slope, prob_harm, degree_harm, score_distro, core_count,
    #                 periodMin, periodCount, timeout, solutionLimit, lowerBound, upperBound, threadsPerTest):
    myTaskSet = TaskSet(1.0, 0.08, 0.12, .55, 0.0, 0, 2, FIXED, 1,
                        100, 1, verbose=True, weakness_threshold=0.5)

    #myTaskSet.integer_costs()

    #print("Printing task system.")
    #myTaskSet.printTaskSystem()
    #print()

    print("Partitioning and printing partitions")
    myTaskSet.partition_worst_fit()

    for i in range(len(myTaskSet.partitions)):
        if False:
            print(f"Printing partition {i}")
            for task in myTaskSet.partitions[i].partition_tasks:
                print(task.to_string(0))
        print(f"Testing partition {i}")
        result=myTaskSet.partitions[i].test_partition()
        print(f"Total util = {myTaskSet.total_util}")
        print(f"success_edf={result[0]}, success_smt={result[1]}")
        print()


if __name__ == '__main__':
    main()

