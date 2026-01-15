import TaskSystem as TS
import numpy as np
import random
import time

# constants to keep track of results
ATTEMPTED = 0
SUCCESS = 1
TOTAL_UTIL_ALL = 2
TOTAL_UTIL_SUCCESS = 3
TOTAL_TIME = 4
MAX_TIME = 5

def run_scenario(min_total_util, max_total_util, num_categories, min_tests_per_category,
                 util_min, util_max, expected_score,
                 slope=0, prob_harm=0, degree_harm=2,
                 score_distro=TS.FIXED, core_count=1, period_min=100, period_count=1, verbose=False, weakness_threshold=1):
    test_range = max_total_util - min_total_util
    category_size = test_range / num_categories
    # "theBins": index 0 is number of task sets in bin, following indicies are how many of those are schedulable for various algorithms
    results_by_util = []
    for i in range(0, num_categories + 1):
        # one extra bin for overflow to prevent index-out-of-bounds
        # first value will be number of tests in range
        # second will be num sucessful
        results_by_util.append([0, 0, 0, 0, 0, 0])
    #print(results_by_util)
    #print(f"min_tests_per_category = {min_tests_per_category}")

    for j in range(0, num_categories):
        #print()
        #print(f"j={j}")
        random_seed = 1234
        while results_by_util[j][0] < min_tests_per_category:
            min_target_util = min_total_util + j * category_size
            max_target_util = min_total_util + (j+1) * category_size
            # make target util a random number between min and max target util
            # this avoids the problem where target utils may tend to cluster towards the lower end of the range
            target_util = random.uniform(min_target_util, max_target_util)
            #print(f"target_util = {target_util}")
            # create and test a system

            my_system = TS.TaskSet(target_util, util_min, util_max, expected_score, slope, prob_harm, degree_harm,
                             score_distro, core_count, period_min, period_count, verbose, weakness_threshold, random_seed)
            random_seed += 1
            which_bin = int(np.floor((my_system.total_util - min_total_util) / category_size))
            if which_bin >= len(results_by_util):
                which_bin = len(results_by_util)-1
            if results_by_util[which_bin][ATTEMPTED] >= min_tests_per_category:
                # no point in going through the whole analysis if we already have enough data here
                continue
            start_time = time.time()
            my_system.partition_worst_fit()
            result=my_system.partitions[0].test_partition()
            stop_time = time.time()
            elapsed_time = stop_time - start_time

            success_smt = result[1]
            # add results to appropriate bin


            total_util = my_system.total_util
            #print(f"{total_util} in bin {which_bin} is {success_smt}")
            results_by_util[which_bin][ATTEMPTED] += 1
            results_by_util[which_bin][TOTAL_UTIL_ALL] += my_system.total_util
            results_by_util[which_bin][TOTAL_TIME] += elapsed_time
            if elapsed_time > results_by_util[which_bin][MAX_TIME]:
                results_by_util[which_bin][MAX_TIME] = elapsed_time
            if success_smt:
                #print("Success SMT")
                results_by_util[which_bin][SUCCESS] += 1
                results_by_util[which_bin][TOTAL_UTIL_SUCCESS] += my_system.total_util
        if verbose:
            for util in results_by_util:
                if util[ATTEMPTED] > 0:
                    print(util[ATTEMPTED], util[SUCCESS], util[SUCCESS] / util[ATTEMPTED])
                else:
                    print(util[ATTEMPTED], util[SUCCESS])
            print()

    return results_by_util


def main():
    min_system_util = 1.0
    max_system_util = 1.50
    num_categories = 20
    min_tests_per_category = 10
    min_task_util = 0.08
    max_task_util = 0.12
    expected_score = 0.55
    slope = 0
    prob_harm = 0
    degree_harm = 0
    score_distro = TS.FIXED
    core_count = 1
    period_min = 100
    period_count = 1
    test = run_scenario(min_system_util, max_system_util, num_categories, min_tests_per_category,
                        min_task_util, max_task_util, expected_score)
    for util in test:
        if util[ATTEMPTED]>0:
            print(util[ATTEMPTED], util[SUCCESS], util[SUCCESS]/util[ATTEMPTED], util[MAX_TIME], end = ",")
            if util[SUCCESS]>0:
                print(util[TOTAL_UTIL_ALL]/util[ATTEMPTED], util[TOTAL_UTIL_SUCCESS]/util[SUCCESS])
        else:
            print(util[ATTEMPTED], util[SUCCESS])


if __name__ == '__main__':
    main()