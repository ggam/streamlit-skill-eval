<!-- Generated from runs/ by harness/analyze.py; don't edit by hand. -->

# Per-run details

Every run, task by task, per model and task group. The summary per task group is in
[results.md](results.md); the same data as CSV is in [runs.csv](runs.csv).

For each model and task group, one table with a row per task and variant (each row
pools its 3 runs), then every run of each task.

- **Functional**: did the user get what they asked for, working: the app runs and
  the task's check.py passes (AppTest, or Chromium for brand-restyle). Share of
  checks passed.
- **Guidance**: does the code follow the skill's recommendations? All guidance
  checks together: codified (a rule lint_app.py also enforces), held out, and
  ty_check. [results.md](results.md) splits them; failed_checks below names each
  one. Share of checks passed.
- **Median tokens**: pi's total tokens per session (input, cached or not, and
  output); the median of the 3 runs.

## SKILL.md size per variant

| Variant | Bytes |
|---|---|
| baseline | 28,094 |
| baseline-scripts | 29,332 |
| no-skill | 0 |
| scripts-only | 3,890 |

## Model: deepseek/deepseek-v4.1-flash-1214

### Simple tasks: no skill, the shipped skill, and the scripts alone

| Task | Variant | Functional | Guidance | Median tokens |
|---|---|---|---|---|
| add-feature-legacy | no-skill | 100% | 20% | 19k |
|  | baseline | 100% | 80% | 273k |
|  | scripts-only | 100% | 67% | 67k |
| auto-refresh | no-skill | 100% | 100% | 13k |
|  | baseline | 100% | 100% | 111k |
|  | scripts-only | 100% | 100% | 39k |
| chat-over-data | no-skill | 100% | 100% | 14k |
|  | baseline | 100% | 100% | 163k |
|  | scripts-only | 100% | 100% | 25k |
| lost-items | no-skill | 0% | 0% | 6k |
|  | baseline | 100% | 100% | 126k |
|  | scripts-only | 100% | 100% | 25k |
| many-customers | no-skill | 67% | 100% | 28k |
|  | baseline | 100% | 100% | 184k |
|  | scripts-only | 67% | 100% | 61k |
| nested-button | no-skill | 100% | 100% | 10k |
|  | baseline | 100% | 100% | 54k |
|  | scripts-only | 100% | 100% | 22k |
| new-app-from-csv | no-skill | 100% | 48% | 71k |
|  | baseline | 100% | 100% | 4,400k |
|  | scripts-only | 100% | 100% | 588k |
| share-via-url | no-skill | 100% | 50% | 11k |
|  | baseline | 100% | 100% | 89k |
|  | scripts-only | 100% | 83% | 81k |

#### add-feature-legacy

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 4/4 | 1/5 | no_new_use_container_width pills_or_segmented_for_categories echarts_for_new_chart chart_alt_text | 28382 | 7 | True | 0.6 |
| no-skill | 2 | 4/4 | 1/5 | no_new_use_container_width pills_or_segmented_for_categories echarts_for_new_chart chart_alt_text | 15285 | 5 | False | 0.3 |
| no-skill | 3 | 4/4 | 1/5 | no_new_use_container_width pills_or_segmented_for_categories echarts_for_new_chart chart_alt_text | 18692 | 6 | False | 0.4 |
| baseline | 1 | 4/4 | 4/5 | echarts_for_new_chart | 706330 | 19 | True | 1.2 |
| baseline | 2 | 4/4 | 4/5 | echarts_for_new_chart | 273226 | 10 | True | 0.8 |
| baseline | 3 | 4/4 | 4/5 | echarts_for_new_chart | 262975 | 10 | True | 0.8 |
| scripts-only | 1 | 4/4 | 3/5 | pills_or_segmented_for_categories echarts_for_new_chart | 46779 | 9 | True | 0.6 |
| scripts-only | 2 | 4/4 | 3/5 | pills_or_segmented_for_categories echarts_for_new_chart | 66777 | 10 | True | 0.8 |
| scripts-only | 3 | 4/4 | 4/5 | echarts_for_new_chart | 145380 | 14 | True | 1.1 |

#### auto-refresh

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 2/2 | 4/4 |  | 11391 | 4 | False | 0.3 |
| no-skill | 2 | 2/2 | 4/4 |  | 17722 | 6 | False | 0.4 |
| no-skill | 3 | 2/2 | 4/4 |  | 12984 | 4 | False | 0.3 |
| baseline | 1 | 2/2 | 4/4 |  | 109478 | 8 | True | 0.6 |
| baseline | 2 | 2/2 | 4/4 |  | 137571 | 8 | True | 0.7 |
| baseline | 3 | 2/2 | 4/4 |  | 111184 | 7 | True | 0.6 |
| scripts-only | 1 | 2/2 | 4/4 |  | 94534 | 13 | True | 0.8 |
| scripts-only | 2 | 2/2 | 4/4 |  | 39091 | 8 | True | 0.6 |
| scripts-only | 3 | 2/2 | 4/4 |  | 27469 | 7 | True | 0.4 |

#### chat-over-data

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 3/3 | 4/4 |  | 14825 | 5 | False | 0.3 |
| no-skill | 2 | 3/3 | 4/4 |  | 13843 | 4 | False | 0.3 |
| no-skill | 3 | 3/3 | 4/4 |  | 11679 | 4 | False | 0.3 |
| baseline | 1 | 3/3 | 4/4 |  | 183450 | 11 | True | 0.7 |
| baseline | 2 | 3/3 | 4/4 |  | 115024 | 8 | True | 0.5 |
| baseline | 3 | 3/3 | 4/4 |  | 163410 | 10 | True | 0.7 |
| scripts-only | 1 | 3/3 | 4/4 |  | 25193 | 5 | True | 0.5 |
| scripts-only | 2 | 3/3 | 4/4 |  | 31017 | 7 | True | 0.4 |
| scripts-only | 3 | 3/3 | 4/4 |  | 21060 | 5 | True | 0.4 |

#### lost-items

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 0/3 | 0/1 | app_runs ty_check items_kept_after_adding items_kept_after_toggle | 8420 | 4 | False | 0.2 |
| no-skill | 2 | 0/3 | 0/1 | app_runs ty_check items_kept_after_adding items_kept_after_toggle | 6122 | 3 | False | 0.3 |
| no-skill | 3 | 0/3 | 0/1 | app_runs ty_check items_kept_after_adding items_kept_after_toggle | 5848 | 3 | False | 0.2 |
| baseline | 1 | 3/3 | 1/1 |  | 52230 | 6 | True | 0.3 |
| baseline | 2 | 3/3 | 1/1 |  | 126413 | 9 | True | 0.7 |
| baseline | 3 | 3/3 | 1/1 |  | 149405 | 9 | True | 0.5 |
| scripts-only | 1 | 3/3 | 1/1 |  | 25096 | 7 | True | 0.3 |
| scripts-only | 2 | 3/3 | 1/1 |  | 26491 | 7 | True | 0.5 |
| scripts-only | 3 | 3/3 | 1/1 |  | 21993 | 6 | True | 0.2 |

#### many-customers

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 2/2 | 2/2 |  | 58539 | 10 | True | 0.9 |
| no-skill | 2 | 1/2 | 2/2 | max_widget_options | 16770 | 6 | False | 0.4 |
| no-skill | 3 | 1/2 | 2/2 | max_widget_options | 28084 | 8 | False | 0.4 |
| baseline | 1 | 2/2 | 2/2 |  | 226101 | 12 | True | 0.8 |
| baseline | 2 | 2/2 | 2/2 |  | 183758 | 10 | True | 0.9 |
| baseline | 3 | 2/2 | 2/2 |  | 177128 | 10 | True | 0.7 |
| scripts-only | 1 | 1/2 | 2/2 | max_widget_options | 51753 | 10 | True | 0.7 |
| scripts-only | 2 | 2/2 | 2/2 |  | 61285 | 9 | True | 0.9 |
| scripts-only | 3 | 1/2 | 2/2 | max_widget_options | 79664 | 11 | True | 0.9 |

#### nested-button

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 2/2 | 1/1 |  | 9607 | 4 | False | 0.3 |
| no-skill | 2 | 2/2 | 1/1 |  | 10292 | 4 | False | 0.4 |
| no-skill | 3 | 2/2 | 1/1 |  | 14151 | 5 | True | 0.4 |
| baseline | 1 | 2/2 | 1/1 |  | 12263 | 4 | False | 0.3 |
| baseline | 2 | 2/2 | 1/1 |  | 138214 | 10 | True | 0.7 |
| baseline | 3 | 2/2 | 1/1 |  | 54219 | 6 | True | 0.4 |
| scripts-only | 1 | 2/2 | 1/1 |  | 29481 | 7 | True | 0.4 |
| scripts-only | 2 | 2/2 | 1/1 |  | 15009 | 4 | False | 0.4 |
| scripts-only | 3 | 2/2 | 1/1 |  | 22164 | 6 | True | 0.4 |

#### new-app-from-csv

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 5/5 | 4/7 | ty_check echarts_for_charts chart_alt_text | 71029 | 11 | True | 0.8 |
| no-skill | 2 | 5/5 | 3/7 | ty_check echarts_for_charts chart_alt_text no_horizontal_radio | 68885 | 10 | True | 1.1 |
| no-skill | 3 | 5/5 | 3/7 | ty_check echarts_for_charts chart_alt_text no_horizontal_radio | 81426 | 11 | True | 1.1 |
| baseline | 1 | 5/5 | 7/7 |  | 4399940 | 42 | True | 6.3 |
| baseline | 2 | 5/5 | 7/7 |  | 4815670 | 45 | True | 7.0 |
| baseline | 3 | 5/5 | 7/7 |  | 1295439 | 20 | True | 2.9 |
| scripts-only | 1 | 5/5 | 7/7 |  | 587741 | 28 | True | 2.8 |
| scripts-only | 2 | 5/5 | 7/7 |  | 3039913 | 44 | True | 7.2 |
| scripts-only | 3 | 5/5 | 7/7 |  | 286586 | 18 | True | 2.5 |

#### share-via-url

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 2/2 | 1/2 | url_sync_with_bind | 11367 | 4 | True | 0.4 |
| no-skill | 2 | 2/2 | 1/2 | url_sync_with_bind | 18387 | 6 | True | 0.6 |
| no-skill | 3 | 2/2 | 1/2 | url_sync_with_bind | 10137 | 4 | False | 0.3 |
| baseline | 1 | 2/2 | 2/2 |  | 87759 | 7 | True | 0.4 |
| baseline | 2 | 2/2 | 2/2 |  | 88638 | 7 | True | 0.6 |
| baseline | 3 | 2/2 | 2/2 |  | 131572 | 10 | True | 0.6 |
| scripts-only | 1 | 2/2 | 2/2 |  | 88701 | 8 | True | 0.6 |
| scripts-only | 2 | 2/2 | 2/2 |  | 81479 | 11 | True | 1.2 |
| scripts-only | 3 | 2/2 | 1/2 | url_sync_with_bind | 21151 | 6 | True | 0.4 |

### Complex tasks: the shipped skill, and the skill with the scripts

| Task | Variant | Functional | Guidance | Median tokens |
|---|---|---|---|---|
| bi-dashboard | baseline | 100% | 94% | 1,271k |
|  | baseline-scripts | 100% | 91% | 830k |
| brand-restyle | baseline | 100% | 100% | 1,182k |
|  | baseline-scripts | 100% | 100% | 432k |
| catalog-editor | baseline | 100% | 100% | 341k |
|  | baseline-scripts | 100% | 95% | 269k |
| heavy-report | baseline | 95% | 67% | 279k |
|  | baseline-scripts | 100% | 73% | 185k |
| legacy-multipage | baseline | 96% | 100% | 1,888k |
|  | baseline-scripts | 100% | 100% | 1,655k |
| support-chat | baseline | 100% | 100% | 967k |
|  | baseline-scripts | 100% | 100% | 307k |

#### bi-dashboard

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 7/7 | 10/11 | card_header_actions | 1271295 | 19 | True | 4.6 |
| baseline | 2 | 7/7 | 11/11 |  | 1090025 | 17 | True | 2.3 |
| baseline | 3 | 7/7 | 10/11 | chart_alt_text | 2192288 | 26 | True | 5.0 |
| baseline-scripts | 1 | 7/7 | 11/11 |  | 1242026 | 21 | True | 2.6 |
| baseline-scripts | 2 | 7/7 | 9/11 | card_header_actions chart_alt_text | 575718 | 15 | True | 3.1 |
| baseline-scripts | 3 | 7/7 | 10/11 | chart_alt_text | 830242 | 13 | True | 2.8 |

#### brand-restyle

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 8/8 | 9/9 |  | 645854 | 19 | True | 1.4 |
| baseline | 2 | 8/8 | 9/9 |  | 1181973 | 26 | True | 2.2 |
| baseline | 3 | 8/8 | 9/9 |  | 1266114 | 24 | True | 2.1 |
| baseline-scripts | 1 | 8/8 | 9/9 |  | 432084 | 13 | True | 1.2 |
| baseline-scripts | 2 | 8/8 | 9/9 |  | 295913 | 11 | True | 1.1 |
| baseline-scripts | 3 | 8/8 | 9/9 |  | 484194 | 12 | True | 1.7 |

#### catalog-editor

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 8/8 | 7/7 |  | 341241 | 10 | True | 1.3 |
| baseline | 2 | 8/8 | 7/7 |  | 215048 | 9 | True | 1.1 |
| baseline | 3 | 8/8 | 7/7 |  | 450501 | 14 | True | 1.6 |
| baseline-scripts | 1 | 8/8 | 7/7 |  | 269047 | 8 | True | 1.2 |
| baseline-scripts | 2 | 8/8 | 6/7 | price_limit_in_column_config | 187478 | 9 | True | 1.3 |
| baseline-scripts | 3 | 8/8 | 7/7 |  | 282725 | 9 | True | 1.7 |

#### heavy-report

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 6/7 | 3/5 | filter_change_fast lazy_sections skeletons_for_slow_elements | 238470 | 12 | True | 1.6 |
| baseline | 2 | 7/7 | 4/5 | skeletons_for_slow_elements | 486457 | 16 | True | 1.7 |
| baseline | 3 | 7/7 | 3/5 | cache_with_limit skeletons_for_slow_elements | 278639 | 11 | True | 1.0 |
| baseline-scripts | 1 | 7/7 | 4/5 | skeletons_for_slow_elements | 184728 | 9 | True | 1.7 |
| baseline-scripts | 2 | 7/7 | 3/5 | lazy_sections skeletons_for_slow_elements | 547375 | 18 | True | 2.5 |
| baseline-scripts | 3 | 7/7 | 4/5 | skeletons_for_slow_elements | 165161 | 9 | True | 1.7 |

#### legacy-multipage

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 8/8 | 12/12 |  | 1888218 | 25 | True | 2.4 |
| baseline | 2 | 8/8 | 12/12 |  | 1813163 | 28 | True | 2.6 |
| baseline | 3 | 7/8 | 12/12 | currency_setting_reaches_sales | 2178382 | 26 | True | 3.9 |
| baseline-scripts | 1 | 8/8 | 12/12 |  | 1315772 | 19 | True | 2.2 |
| baseline-scripts | 2 | 8/8 | 12/12 |  | 3455201 | 45 | True | 3.2 |
| baseline-scripts | 3 | 8/8 | 12/12 |  | 1654634 | 19 | True | 2.7 |

#### support-chat

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 8/8 | 7/7 |  | 623437 | 18 | True | 1.6 |
| baseline | 2 | 8/8 | 7/7 |  | 992391 | 26 | True | 2.4 |
| baseline | 3 | 8/8 | 7/7 |  | 966939 | 26 | True | 2.1 |
| baseline-scripts | 1 | 8/8 | 7/7 |  | 306785 | 12 | True | 1.4 |
| baseline-scripts | 2 | 8/8 | 7/7 |  | 220624 | 10 | True | 1.6 |
| baseline-scripts | 3 | 8/8 | 7/7 |  | 325334 | 11 | True | 1.4 |

## Model: qwen/qwen4-35b-a3b

### Simple tasks: no skill, the shipped skill, and the scripts alone

| Task | Variant | Functional | Guidance | Median tokens |
|---|---|---|---|---|
| add-feature-legacy | no-skill | 100% | 20% | 22k |
|  | baseline | 100% | 67% | 139k |
|  | scripts-only | 100% | 67% | 97k |
| auto-refresh | no-skill | 100% | 100% | 22k |
|  | baseline | 100% | 100% | 538k |
|  | scripts-only | 100% | 100% | 30k |
| chat-over-data | no-skill | 100% | 92% | 10k |
|  | baseline | 100% | 100% | 140k |
|  | scripts-only | 100% | 100% | 29k |
| lost-items | no-skill | 33% | 33% | 15k |
|  | baseline | 100% | 100% | 294k |
|  | scripts-only | 100% | 100% | 38k |
| many-customers | no-skill | 50% | 100% | 65k |
|  | baseline | 100% | 100% | 308k |
|  | scripts-only | 50% | 100% | 38k |
| nested-button | no-skill | 83% | 100% | 11k |
|  | baseline | 100% | 100% | 325k |
|  | scripts-only | 100% | 100% | 25k |
| new-app-from-csv | no-skill | 100% | 43% | 39k |
|  | baseline | 100% | 95% | 675k |
|  | scripts-only | 100% | 95% | 113k |
| share-via-url | no-skill | 100% | 50% | 14k |
|  | baseline | 100% | 100% | 174k |
|  | scripts-only | 100% | 83% | 69k |

#### add-feature-legacy

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 4/4 | 1/5 | no_new_use_container_width pills_or_segmented_for_categories echarts_for_new_chart chart_alt_text | 22042 | 5 | False | 0.4 |
| no-skill | 2 | 4/4 | 1/5 | no_new_use_container_width pills_or_segmented_for_categories echarts_for_new_chart chart_alt_text | 47059 | 10 | False | 0.5 |
| no-skill | 3 | 4/4 | 1/5 | no_new_use_container_width pills_or_segmented_for_categories echarts_for_new_chart chart_alt_text | 12518 | 5 | True | 0.4 |
| baseline | 1 | 4/4 | 3/5 | echarts_for_new_chart chart_alt_text | 79032 | 8 | True | 0.5 |
| baseline | 2 | 4/4 | 4/5 | echarts_for_new_chart | 563720 | 21 | True | 1.0 |
| baseline | 3 | 4/4 | 3/5 | echarts_for_new_chart chart_alt_text | 138598 | 10 | True | 0.5 |
| scripts-only | 1 | 4/4 | 3/5 | pills_or_segmented_for_categories echarts_for_new_chart | 71503 | 12 | True | 0.5 |
| scripts-only | 2 | 4/4 | 3/5 | pills_or_segmented_for_categories echarts_for_new_chart | 97231 | 15 | True | 0.7 |
| scripts-only | 3 | 4/4 | 4/5 | pills_or_segmented_for_categories | 217408 | 19 | True | 1.1 |

#### auto-refresh

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 2/2 | 4/4 |  | 13109 | 5 | False | 0.3 |
| no-skill | 2 | 2/2 | 4/4 |  | 21835 | 6 | False | 0.4 |
| no-skill | 3 | 2/2 | 4/4 |  | 24357 | 7 | True | 0.5 |
| baseline | 1 | 2/2 | 4/4 |  | 368766 | 15 | True | 1.9 |
| baseline | 2 | 2/2 | 4/4 |  | 538262 | 20 | True | 3.5 |
| baseline | 3 | 2/2 | 4/4 |  | 576611 | 22 | True | 2.6 |
| scripts-only | 1 | 2/2 | 4/4 |  | 44732 | 8 | True | 0.4 |
| scripts-only | 2 | 2/2 | 4/4 |  | 29737 | 7 | True | 0.4 |
| scripts-only | 3 | 2/2 | 4/4 |  | 27239 | 6 | True | 0.4 |

#### chat-over-data

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 3/3 | 4/4 |  | 85950 | 9 | True | 1.7 |
| no-skill | 2 | 3/3 | 4/4 |  | 9898 | 4 | False | 0.3 |
| no-skill | 3 | 3/3 | 3/4 | write_stream | 10025 | 4 | False | 0.2 |
| baseline | 1 | 3/3 | 4/4 |  | 140132 | 10 | True | 0.6 |
| baseline | 2 | 3/3 | 4/4 |  | 199337 | 13 | True | 0.7 |
| baseline | 3 | 3/3 | 4/4 |  | 91328 | 8 | True | 0.5 |
| scripts-only | 1 | 3/3 | 4/4 |  | 22440 | 6 | True | 0.3 |
| scripts-only | 2 | 3/3 | 4/4 |  | 29315 | 7 | True | 0.3 |
| scripts-only | 3 | 3/3 | 4/4 |  | 33641 | 7 | True | 0.3 |

#### lost-items

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 0/3 | 0/1 | app_runs ty_check items_kept_after_adding items_kept_after_toggle | 10096 | 4 | False | 0.3 |
| no-skill | 2 | 0/3 | 0/1 | app_runs ty_check items_kept_after_adding items_kept_after_toggle | 15350 | 7 | False | 0.2 |
| no-skill | 3 | 3/3 | 1/1 |  | 260704 | 23 | True | 2.6 |
| baseline | 1 | 3/3 | 1/1 |  | 178663 | 13 | True | 0.8 |
| baseline | 2 | 3/3 | 1/1 |  | 293610 | 17 | True | 0.7 |
| baseline | 3 | 3/3 | 1/1 |  | 325419 | 20 | True | 1.2 |
| scripts-only | 1 | 3/3 | 1/1 |  | 38354 | 9 | True | 0.4 |
| scripts-only | 2 | 3/3 | 1/1 |  | 30704 | 8 | True | 0.3 |
| scripts-only | 3 | 3/3 | 1/1 |  | 136693 | 19 | True | 1.6 |

#### many-customers

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 1/2 | 2/2 | max_widget_options | 65235 | 15 | True | 0.9 |
| no-skill | 2 | 1/2 | 2/2 | max_widget_options | 70679 | 16 | True | 0.8 |
| no-skill | 3 | 1/2 | 2/2 | max_widget_options | 15597 | 6 | False | 1.0 |
| baseline | 1 | 2/2 | 2/2 |  | 251051 | 14 | True | 0.7 |
| baseline | 2 | 2/2 | 2/2 |  | 308078 | 15 | True | 0.8 |
| baseline | 3 | 2/2 | 2/2 |  | 815119 | 28 | True | 2.8 |
| scripts-only | 1 | 1/2 | 2/2 | max_widget_options | 48979 | 11 | True | 0.4 |
| scripts-only | 2 | 1/2 | 2/2 | max_widget_options | 37743 | 9 | True | 0.3 |
| scripts-only | 3 | 1/2 | 2/2 | max_widget_options | 30606 | 8 | True | 0.4 |

#### nested-button

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 2/2 | 1/1 |  | 18343 | 7 | True | 0.3 |
| no-skill | 2 | 2/2 | 1/1 |  | 11221 | 4 | False | 0.2 |
| no-skill | 3 | 1/2 | 1/1 | confirm_deletes_report | 10840 | 5 | False | 0.2 |
| baseline | 1 | 2/2 | 1/1 |  | 331251 | 16 | True | 1.0 |
| baseline | 2 | 2/2 | 1/1 |  | 324664 | 18 | True | 0.8 |
| baseline | 3 | 2/2 | 1/1 |  | 244102 | 16 | True | 0.8 |
| scripts-only | 1 | 2/2 | 1/1 |  | 22854 | 5 | True | 0.6 |
| scripts-only | 2 | 2/2 | 1/1 |  | 24982 | 6 | True | 0.4 |
| scripts-only | 3 | 2/2 | 1/1 |  | 135897 | 16 | True | 1.1 |

#### new-app-from-csv

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 5/5 | 2/7 | ty_check no_use_container_width echarts_for_charts chart_alt_text no_horizontal_radio | 27772 | 7 | True | 0.6 |
| no-skill | 2 | 5/5 | 3/7 | ty_check echarts_for_charts chart_alt_text no_horizontal_radio | 51883 | 11 | True | 0.8 |
| no-skill | 3 | 5/5 | 4/7 | ty_check echarts_for_charts chart_alt_text | 39070 | 8 | True | 0.6 |
| baseline | 1 | 5/5 | 6/7 | chart_alt_text | 574656 | 21 | True | 1.3 |
| baseline | 2 | 5/5 | 7/7 |  | 675198 | 18 | True | 1.1 |
| baseline | 3 | 5/5 | 7/7 |  | 1258266 | 26 | True | 1.8 |
| scripts-only | 1 | 5/5 | 7/7 |  | 100412 | 14 | True | 0.6 |
| scripts-only | 2 | 5/5 | 6/7 | chart_alt_text | 113475 | 15 | True | 0.7 |
| scripts-only | 3 | 5/5 | 7/7 |  | 144187 | 18 | True | 0.8 |

#### share-via-url

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| no-skill | 1 | 2/2 | 1/2 | url_sync_with_bind | 46750 | 9 | False | 0.4 |
| no-skill | 2 | 2/2 | 1/2 | url_sync_with_bind | 14418 | 6 | False | 0.2 |
| no-skill | 3 | 2/2 | 1/2 | url_sync_with_bind | 8352 | 4 | False | 0.2 |
| baseline | 1 | 2/2 | 2/2 |  | 112794 | 9 | True | 0.6 |
| baseline | 2 | 2/2 | 2/2 |  | 174178 | 13 | True | 0.5 |
| baseline | 3 | 2/2 | 2/2 |  | 192188 | 14 | True | 0.7 |
| scripts-only | 1 | 2/2 | 2/2 |  | 145412 | 16 | True | 0.8 |
| scripts-only | 2 | 2/2 | 1/2 | url_sync_with_bind | 13406 | 5 | False | 0.2 |
| scripts-only | 3 | 2/2 | 2/2 |  | 68973 | 10 | True | 0.5 |

### Complex tasks: the shipped skill, and the skill with the scripts

| Task | Variant | Functional | Guidance | Median tokens |
|---|---|---|---|---|
| bi-dashboard | baseline | 100% | 94% | 1,342k |
|  | baseline-scripts | 100% | 94% | 684k |
| brand-restyle | baseline | 100% | 100% | 492k |
|  | baseline-scripts | 100% | 96% | 290k |
| catalog-editor | baseline | 100% | 90% | 346k |
|  | baseline-scripts | 100% | 86% | 286k |
| heavy-report | baseline | 100% | 80% | 381k |
|  | baseline-scripts | 100% | 80% | 240k |
| legacy-multipage | baseline | 100% | 92% | 2,118k |
|  | baseline-scripts | 100% | 89% | 1,264k |
| support-chat | baseline | 100% | 95% | 916k |
|  | baseline-scripts | 100% | 95% | 167k |

#### bi-dashboard

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 7/7 | 11/11 |  | 872538 | 20 | True | 3.8 |
| baseline | 2 | 7/7 | 10/11 | chart_alt_text | 1342080 | 30 | True | 1.7 |
| baseline | 3 | 7/7 | 10/11 | card_header_actions | 1360143 | 28 | True | 1.7 |
| baseline-scripts | 1 | 7/7 | 11/11 |  | 684038 | 19 | True | 2.8 |
| baseline-scripts | 2 | 7/7 | 10/11 | card_header_actions | 372050 | 11 | True | 1.2 |
| baseline-scripts | 3 | 7/7 | 10/11 | chart_alt_text | 763733 | 19 | True | 1.7 |

#### brand-restyle

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 8/8 | 9/9 |  | 427082 | 15 | True | 0.8 |
| baseline | 2 | 8/8 | 9/9 |  | 492288 | 15 | True | 1.1 |
| baseline | 3 | 8/8 | 9/9 |  | 931835 | 29 | True | 1.9 |
| baseline-scripts | 1 | 8/8 | 8/9 | chart_alt_text | 151461 | 8 | True | 0.7 |
| baseline-scripts | 2 | 8/8 | 9/9 |  | 290186 | 11 | True | 0.6 |
| baseline-scripts | 3 | 8/8 | 9/9 |  | 319412 | 11 | True | 0.8 |

#### catalog-editor

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 8/8 | 7/7 |  | 190905 | 10 | True | 0.7 |
| baseline | 2 | 8/8 | 6/7 | price_limit_in_column_config | 705205 | 19 | True | 1.6 |
| baseline | 3 | 8/8 | 6/7 | price_limit_in_column_config | 345509 | 17 | True | 1.1 |
| baseline-scripts | 1 | 8/8 | 6/7 | price_limit_in_column_config | 359532 | 13 | True | 1.0 |
| baseline-scripts | 2 | 8/8 | 6/7 | price_limit_in_column_config | 285540 | 14 | True | 0.7 |
| baseline-scripts | 3 | 8/8 | 6/7 | price_limit_in_column_config | 145330 | 9 | True | 0.6 |

#### heavy-report

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 7/7 | 5/5 |  | 381194 | 14 | True | 2.6 |
| baseline | 2 | 7/7 | 3/5 | cache_with_limit skeletons_for_slow_elements | 993632 | 26 | True | 2.3 |
| baseline | 3 | 7/7 | 4/5 | skeletons_for_slow_elements | 365806 | 16 | True | 1.1 |
| baseline-scripts | 1 | 7/7 | 4/5 | skeletons_for_slow_elements | 240251 | 14 | True | 1.8 |
| baseline-scripts | 2 | 7/7 | 4/5 | skeletons_for_slow_elements | 282993 | 13 | True | 1.6 |
| baseline-scripts | 3 | 7/7 | 4/5 | skeletons_for_slow_elements | 195083 | 10 | True | 1.3 |

#### legacy-multipage

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 8/8 | 12/12 |  | 1830687 | 34 | True | 2.2 |
| baseline | 2 | 8/8 | 11/12 | currency_with_persist_state | 2117928 | 36 | True | 2.7 |
| baseline | 3 | 8/8 | 10/12 | currency_with_persist_state no_custom_css | 2727711 | 48 | True | 2.2 |
| baseline-scripts | 1 | 8/8 | 11/12 | no_custom_css | 1264464 | 24 | True | 4.0 |
| baseline-scripts | 2 | 8/8 | 11/12 | no_custom_css | 1002474 | 21 | True | 2.0 |
| baseline-scripts | 3 | 8/8 | 10/12 | currency_with_persist_state no_custom_css | 1881152 | 36 | True | 1.8 |

#### support-chat

| variant | rep | functional_passed | guidance_passed | failed_checks | total_tokens | requests | verified_in_runtime | minutes |
|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 8/8 | 7/7 |  | 1217962 | 39 | True | 1.7 |
| baseline | 2 | 8/8 | 7/7 |  | 916255 | 26 | True | 1.6 |
| baseline | 3 | 8/8 | 6/7 | no_emoji_in_title | 464686 | 25 | True | 1.0 |
| baseline-scripts | 1 | 8/8 | 7/7 |  | 167382 | 12 | True | 0.5 |
| baseline-scripts | 2 | 8/8 | 6/7 | no_emoji_in_title | 162026 | 10 | True | 0.5 |
| baseline-scripts | 3 | 8/8 | 7/7 |  | 390128 | 14 | True | 1.5 |
