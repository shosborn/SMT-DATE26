import math
import networkx as nx


class Partition:
    """
    Gives information about all tasks pinned to a designated core.
    Tests whether tasks can be scheduled (1) without SMT, using EDF, and (2) with SMT.
    Returns two booleans: success_no_smt and success_smt.
    """
    def __init__(self, verbose, weakness_threshold = 1):
        # list of tasks (not IDs)
        # no method in partiton to set this; intended to be set by task system.
        self.partition_tasks = []
        self.partition_periods = []
        self.primary_edges = ()
        self.partition_min_period = 0
        self.total_util_no_smt = 0
        self.verbose = verbose
        # value TBD
        self.hyperperiod = 0
        self.weakness_threshold = weakness_threshold


    def __str__(self):
        """
        :return: string with information about partition.
        """
        total_util = str(self.total_util_no_smt)
        min_period = str(self.partition_min_period)
        task_strings = []
        for t in self.partition_tasks:
            task_strings.append(t.to_string(detail=1))
        all_tasks = "\n".join(task_strings)
        return f"Total util = {total_util}, min period = {min_period} all tasks:\n{all_tasks}"

    def max_overall_cost(self, id_to_exclude=-1):
        """
        Returns the maximum overall cost of any task on the core paired with any other task on core.
        Excludes task indicated by id_to_exclude
        Tasks that do not use SMT have only their solo costs considered
        """
        max_cost = 0
        t_1 = 0
        t_2 = 0
        worst_task = -1
        enemy_task = -1
        for t in self.partition_tasks:
            if t.permID == id_to_exclude:
                continue
            if t.smt_permitted:
                max_cost = max(max_cost, t.max_cost_given_core)

            else:
                max_cost = max(max_cost, t.cost)

            if t.max_cost_given_core == max_cost:
                worst_task = t.permID
                if t.smt_permitted:
                    enemy_task = t.worst_enemy_on_core
                else:
                    enemy_task = None
        return max_cost, worst_task, enemy_task

    def max_solo_cost(self):
        """
        Returns the maximum solo cost of any task on the partition.
        Excludes tasks that have been flagged to not use SMT.
        """
        max_solo_cost = 0
        for task in self.partition_tasks:
            if task.smt_permitted and task.cost > max_solo_cost:
                max_solo_cost = task.cost
        return max_solo_cost

    def solo_cost_by_id(self, id):
        """
        :param id: id of task to get solo cost of.
        :return: solo cost of task with given id. Returns -1 if task not found.
        """
        for task in self.partition_tasks:
            if task.permID == id:
                return task.cost
        print(f"Warning: task {id} not found by solo_cost_by_id")
        return None

    def min_solo_cost(self):
        """
        :return: min solo cost of any task on the partition. Excludes tasks that have been flagged to not use SMT.
        """
        min_solo_cost = math.inf
        for task in self.partition_tasks:
            if not task.no_smt and task.cost < min_solo_cost and task.permID > 0:
                min_solo_cost = task.cost
        return min_solo_cost

    def set_min_period(self):
        """
        Sets the minimum period on the partition as a property of partition
        """
        self.partition_min_period = min(self.partition_periods)

    def set_hyperperiod(self):
        """Sets the partition's hyperperiod as a property"""
        self.hyperperiod = math.lcm(*self.partition_periods)

    def set_max_costs(self):
        """Set the max cost for each task given others on the partition"""
        for i in range(len(self.partition_tasks)):
            t = self.partition_tasks[i]
            if t.smt_permitted:
                max_cost = -5
                for other in self.partition_tasks:
                    if other.smt_permitted and t.allCosts[other.permID] > max_cost:
                        max_cost = t.allCosts[other.permID]
                        enemy = other.permID
                t.max_cost_given_core = max_cost
                t.worst_enemy_on_core = enemy
            else:
                t.max_cost_given_core = t.cost
                t.worst_enemy_on_core = None

    def set_tails(self):
        '''
        For each task, find the tail, i.e. the maximum time it can execute after its partner has finished
        '''
        for task_1 in self.partition_tasks:
            tail = 0
            if not task_1.smt_permitted:
                continue

            for task_2 in self.partition_tasks:
                if task_2.smt_permitted:
                    difference = task_1.allCosts[task_2.permID] - task_2.allCosts[task_1.permID]
                    if difference > tail:
                        tail = difference
            task_1.tail = tail

    def cost_smt_prohibited_tasks(self):
        no_smt_cost = 0
        for task in self.partition_tasks:
            if not task.smt_permitted:
                no_smt_cost += task.cost
        return no_smt_cost


    def create_graph(self, which_graph, carry_in_task = None, carry_out_task = None):
        '''
        Names of graphs differ from names used in paper
        :return:
        '''
        edge_list = []
        if carry_in_task is None:
            carry_in_ID = None
        else:
            carry_in_ID = carry_in_task.permID
        for task_1 in self.partition_tasks:
            #pair_found = False
            if not task_1.smt_permitted:
                if self.verbose:
                    print(f" Creating graph. SMT prohibited for task {task_1.permID} with {task_1.cost}.")
                continue
            for task_2 in self.partition_tasks:
                if which_graph == 3 and task_2.permID == carry_in_ID:
                    continue
                # graph 3 excludes the carry-in
                # no assumptions about how tasks are ordered in partition_tasks
                if task_1.permID >= task_2.permID:
                    # this edge has already been created
                    continue
                # To-Do: allow for SMT not permitted
                if not task_2.smt_permitted:
                    if self.verbose:
                        print(f"Creating graph. SMT prohibited for task {task_2.permID} with {task_2.cost}.")
                    continue
                #pair_found = True
                cost_1 = task_1.allCosts[task_2.permID]
                cost_2 = task_2.allCosts[task_1.permID]
                edge_cost = max(cost_1, cost_2)
                edge = (task_1.permID, task_2.permID, {'weight' : edge_cost})
                edge_list.append(edge)

        # add a solo node
        if which_graph == 3 or which_graph == 1:
            # only graphs 1 and 3 support solo nodes
            # any task can be solo
            for task_1 in self.partition_tasks:
                if task_1.smt_permitted:
                    solo_cost = task_1.allCosts[task_1.permID]
                    edge = (task_1.permID, 'solo', {'weight': solo_cost})
                    edge_list.append(edge)

        G = nx.Graph(edge_list)
        return G


    def detailed_smt_permitted(self):
        # sort tasks so weakest task comes first
        self.partition_tasks.sort(key=lambda x: x.weakness, reverse=True)
        for t1 in self.partition_tasks:
            if t1.smt_permitted:
                for t2 in self.partition_tasks:
                    if t2.smt_permitted and t1.allCosts[t2.permID]>t1.cost * (1+self.weakness_threshold):
                        t1.smt_permitted = False
                        break



    def print_graph_details(self, task_graph, max_exec_and_wait, max_matching):
        """
        Print both the entire graph and the max matching.
        :param task_graph:
        :param max_exec_and_wait:
        :param max_matching:
        :return:
        """
        print("GRAPH DETAILS")
        print(f"max_exec_and_wait={max_exec_and_wait}")
        print(f" task_graph {task_graph}")
        # for e in list(task_graph.edges.items()):
        #    print(e)
        print("Printing edges in max matching")
        for edge in max_matching:
            node_1 = edge[0]
            node_2 = edge[1]
            if node_1 == -1:
                task_1_solo_cost = 0
            else:
                task_1_solo_cost = self.solo_cost_by_id(node_1)
            if node_2 == -1:
                task_2_solo_cost = 0
            else:
                task_2_solo_cost = self.solo_cost_by_id(node_2)

            weight = task_graph[node_1][node_2]['weight']
            if task_1_solo_cost == None:
                sum = task_2_solo_cost
            elif task_2_solo_cost == None:
                sum = task_1_solo_cost
            else:
                sum = task_1_solo_cost + task_2_solo_cost
            print(edge, " C1=", task_1_solo_cost, " C2=", task_2_solo_cost, " sum=", sum, " weight=", weight, sep="")
        print("END GRAPH DETAILS")
        print()

    def test_partition(self):
        """
        Find the total partition utilization and test whether it is less than 1.
        To-do: add a check for whether the partition is schedulable with SMT.
        :return: booleans for schedulability with and without SMT.
        """
        partition_util = 0
        for task in self.partition_tasks:
            partition_util += task.util
        success_no_smt = partition_util <= 1

        if self.verbose:
            print("Printing all tasks in partition.")
            for t in self.partition_tasks:
                print(t.to_string(0))
                print()
        # create the primary edges
        #self.define_primary_edges()
        self.detailed_smt_permitted()
        worst_task_and_cost = self.max_overall_cost()
        max_task_cost = worst_task_and_cost[0]
        worst_task = worst_task_and_cost[1]
        enemy_task = worst_task_and_cost[2]
        no_smt_cost = self.cost_smt_prohibited_tasks()
        self.set_tails()
        #max_allowable_cost = self.hyperperiod - max_task_cost
        # max_allowable_cost = self.hyperperiod - self.max_solo_cost()

        if self.verbose:
            print(f"max_task_cost={max_task_cost}, worst_task = {worst_task} with enemy {enemy_task}")


        success_smt = True

        # Test 1 is not necessary; jobs that pass T2 will always pass T1
        # Graph names differ from those used in paper, but overall result is the same.

        # Test 2
        max_allowable_cost = self.hyperperiod - no_smt_cost - self.max_solo_cost()
        graph_2 = self.create_graph(which_graph=2, carry_in_task = None)
        max_matching_2 = nx.max_weight_matching(graph_2)
        max_matching_2_weight = 0
        for edge in max_matching_2:
            node_1 = edge[0]
            node_2 = edge[1]
            weight = graph_2[node_1][node_2]['weight']
            max_matching_2_weight += weight
        if max_matching_2_weight >= max_allowable_cost:
            if self.verbose:
                print("Failed test 2. Printing graph 2 details.")
                self.print_graph_details(graph_2, max_exec_and_wait=False, max_matching=max_matching_2)
                print("max_matching_weight=", max_matching_2_weight)
                print()
            success_smt = False
            return success_no_smt, success_smt
        if self.verbose:
            print("Test 2 passed.")

        # Test 3a
        max_allowable_cost = self.hyperperiod - no_smt_cost
        graph_1 = self.create_graph(which_graph=1, carry_in_task=None)
        max_matching_1 = nx.max_weight_matching(graph_1)
        max_matching_1_weight = 0
        for edge in max_matching_2:
            node_1 = edge[0]
            node_2 = edge[1]
        if max_matching_1_weight >= max_allowable_cost:
            if self.verbose:
                print("Failed test 3a. Printing graph 2 details.")
                self.print_graph_details(graph_1, max_exec_and_wait=False, max_matching=max_matching_1)
                print("max_matching_weight=", max_matching_1_weight)
                print()
            success_smt = False
            return success_no_smt, success_smt
        if self.verbose:
            print("Test 3a passed.")


        #Test 3b
        for carry_in in self.partition_tasks:
            # To-Do: Define task tail
            if not carry_in.smt_permitted:
                continue
            max_allowable_cost = self.hyperperiod - no_smt_cost - carry_in.cost
            graph_3 = self.create_graph(which_graph = 3, carry_in_task = carry_in)
            max_matching_3 = nx.max_weight_matching(graph_3)
            max_matching_weight = 0
            for edge in max_matching_3:
                node_1 = edge[0]
                node_2 = edge[1]

                weight = graph_3[node_1][node_2]['weight']
                max_matching_weight += weight
            if max_matching_weight >= max_allowable_cost:
                if self.verbose:
                    print("Failed test 3b. Printing graph 3 details for carry-out task", carry_in.permID)
                    self.print_graph_details(graph_3, max_exec_and_wait=False, max_matching=max_matching_3)
                    print("max_matching_weight=", max_matching_weight)
                    print()
                success_smt = False
                return success_no_smt, success_smt
        if self.verbose:
            print("Test 3 passed.")

        return success_no_smt, success_smt