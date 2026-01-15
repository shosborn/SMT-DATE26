#!/usr/bin/python3

import RunScenario as RS
import TaskSystem as TS
import os.path
from multiprocessing.pool import ThreadPool
import sys

# testing parameters that I do not expect to change
SLOPE = 0
PROB_HARM = 0
DEGREE_HARM = 2
CORE_COUNT = 1
PERIOD_MIN = 100
PERIOD_COUNT = 1
VERBOSE = False
MIN_TOTAL_UTIL = 1.0
MAX_TOTAL_UTIL = 1.5

# values used in the paper
# on a laptop, will take approximately 12 hours to run all tests.
# recommend running from the console rather than an IDE.
# to get much faster results that will still give some idea of the trends involved,
# change MIN_TESTS_PER_CATEGORY to 10 and NUM_CATEGORIES to 10
# reducing the number of categories will tend to make results appear weaker
MIN_TESTS_PER_CATEGORY = 100
NUM_CATEGORIES = 20

# variable testing parameters
# narrow range: top is 1.5x bottom; wide range top is 4x bottom
UTIL_RANGES = [(0.08, 0.32),(0.16, 0.24),(0.06, 0.24),(0.12, 0.18), (0.04, 0.16),(0.08, 0.12),(0.02, 0.08),(0.04, 0.06),
               (0.01, 0.04), (0.02,0.03)]
EXPECTED_SCORE = [0.35, 0.55, 0.75]
# WEAKNESS_THRESHOLD is equivalent to h in the paper.
# WEAKNESS_THESHOLD gives allowed increase; h as defined in the paper is 1 + the threshold,
# i.e. h=1.5 is the equivalent of weakness = 0.5
# setting value arbitrarilly high essentially says SMT will always be permitted
WEAKNESS_THRESHOLD = [0.25, 0.5, 1, float('inf')]
# Fixed = low-variance in the paper
# Expo = high-variance in the paper
RANDOMIZATION = [TS.FIXED, TS.EXPO]

configurations = []
for score_distro in RANDOMIZATION:
    for expected_score in EXPECTED_SCORE:
        for util_range in UTIL_RANGES:
            for wt in WEAKNESS_THRESHOLD:
                config = {}
                config['weakness_threshold'] = wt
                config['min_total_util'] = MIN_TOTAL_UTIL
                config['max_total_util'] = MAX_TOTAL_UTIL
                config['num_categories'] = NUM_CATEGORIES
                config['min_tests_per_category'] = MIN_TESTS_PER_CATEGORY
                config['util_min'] = util_range[0]
                config['util_max'] = util_range[1]
                config['expected_score'] = expected_score
                config['slope'] = SLOPE
                config['prob_harm'] = PROB_HARM
                config['degree_harm'] = DEGREE_HARM
                config['score_distro'] = score_distro
                config['core_count'] = CORE_COUNT
                config['period_min'] = PERIOD_MIN
                config['period_count'] = PERIOD_COUNT
                config['verbose'] = VERBOSE
                configurations.append(config)
            #print(config)


def run_and_save(config):
    results = RS.run_scenario(**config)
    param_list = [str(config["util_min"]), str(config["util_max"]),
                  str(config["expected_score"]), str(config["weakness_threshold"])]
    if config["score_distro"] == TS.FIXED:
        param_list.append('fixed')
    else:
        param_list.append('expo')
    file_name = "-".join(param_list) + ".csv"
    with open(file_name, "a") as f:
        # print the results to file
        # print headers
        print("utilMin", "attempted", "success", "successRate", "totalAvgUtil", "successAvgUtil", "avgTime", "maxTime",
              file=f, sep = ",")
        # print results
        category_number = 0
        for util_category in results:
            min_category_util = ((MAX_TOTAL_UTIL - MIN_TOTAL_UTIL) / NUM_CATEGORIES) * category_number + MIN_TOTAL_UTIL
            if util_category[RS.ATTEMPTED] > 0:
                success_rate = util_category[RS.SUCCESS] / util_category[RS.ATTEMPTED]
                total_avg_util = util_category[RS.TOTAL_UTIL_ALL] / util_category[RS.ATTEMPTED]
                avg_time = util_category[RS.TOTAL_TIME] / util_category[RS.ATTEMPTED]
            else:
                success_rate = 0
                total_avg_util = 0
                avg_time = 0
            if util_category[RS.SUCCESS] > 0:
                success_avg_util = util_category[RS.TOTAL_UTIL_SUCCESS] / util_category[RS.SUCCESS]
            else:
                success_avg_util = 0
            print(min_category_util, util_category[RS.ATTEMPTED], util_category[RS.SUCCESS], success_rate,
                  total_avg_util, success_avg_util, avg_time, util_category[RS.MAX_TIME], sep=",", file=f)
            category_number += 1
    print(file_name)

if __name__ == '__main__':
    with ThreadPool(processes = len(configurations)) as pool:
        for res_tup in pool.imap_unordered(run_and_save, configurations):
            pass