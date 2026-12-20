<!-- Generated from runs/ by harness/results.py; don't edit by hand. -->

# Results

The goal is to cut the skill's cost while keeping its quality. So for each task
group and model, quality comes first: did the variant pass the same checks as
baseline, and if not, on which tasks? Cost is then compared task by task; where
quality didn't hold, the lower cost doesn't count as a saving.

Each task ran 3 times per variant and model. With so few runs, a difference of one
or two checks is noise; a check that fails in most runs of one variant and none of
another is not.

- **Runs fully working**: runs where every functional check passed (a crash fails
  several checks at once; here it counts once).
- **Functional, codified guidance, held-out guidance, ty_check**: checks passed,
  summed over every run (see [tasks/README.md](../tasks/README.md)). Codified
  guidance checks test a rule `lint_app.py` also enforces, so a variant with the
  lint is expected to pass them; held-out ones test what the lint doesn't cover.
- **Tokens**: pi's `totalTokens` summed over the session (input, cached or not, and
  output); per task, the median of the 3 runs.

Every run behind these tables, task by task: [runs.md](runs.md).

## deepseek/deepseek-v4.1-flash-1214

### Simple tasks: no skill, the shipped skill, and the scripts alone

8 tasks, 3 runs each; runs per variant: no-skill 24, baseline 24, scripts-only 24.

#### 1. Quality

| Variant | Runs fully working | Functional | Codified guidance | Held-out guidance | ty_check |
|---|---|---|---|---|---|
| no-skill | 19/24 (79%) | 58/69 (84%) | 10/30 (33%) | 21/24 (88%) | 18/24 (75%) |
| baseline | 24/24 (100%) | 69/69 (100%) | 27/30 (90%) | 24/24 (100%) | 24/24 (100%) |
| scripts-only | 22/24 (92%) | 67/69 (97%) | 26/30 (87%) | 22/24 (92%) | 24/24 (100%) |

Every check that failed in some run, and in how many runs of each variant:

| Task | Check | Kind | no-skill | baseline | scripts-only |
|---|---|---|---|---|---|
| add-feature-legacy | `chart_alt_text` | codified | 3/3 |  |  |
| add-feature-legacy | `echarts_for_new_chart` | codified | 3/3 | 3/3 | 3/3 |
| add-feature-legacy | `no_new_use_container_width` | codified | 3/3 |  |  |
| add-feature-legacy | `pills_or_segmented_for_categories` | held out | 3/3 |  | 2/3 |
| lost-items | `app_runs` | functional | 3/3 |  |  |
| lost-items | `items_kept_after_adding` | functional | 3/3 |  |  |
| lost-items | `items_kept_after_toggle` | functional | 3/3 |  |  |
| lost-items | `ty_check` | ty | 3/3 |  |  |
| many-customers | `max_widget_options` | functional | 2/3 |  | 2/3 |
| new-app-from-csv | `chart_alt_text` | codified | 3/3 |  |  |
| new-app-from-csv | `echarts_for_charts` | codified | 3/3 |  |  |
| new-app-from-csv | `no_horizontal_radio` | codified | 2/3 |  |  |
| new-app-from-csv | `ty_check` | ty | 3/3 |  |  |
| share-via-url | `url_sync_with_bind` | codified | 3/3 |  | 1/3 |

#### 2. Cost

Median tokens per run, per task, and the ratio to baseline:

| Task | no-skill | baseline | scripts-only |
|---|---|---|---|
| add-feature-legacy | 19k (0.07×) | 273k | 67k (0.24×) |
| auto-refresh | 13k (0.12×) | 111k | 39k (0.35×) |
| chat-over-data | 14k (0.08×) | 163k | 25k (0.15×) |
| lost-items | 6k (0.05×) | 126k | 25k (0.20×) |
| many-customers | 28k (0.15×) | 184k | 61k (0.33×) |
| nested-button | 10k (0.19×) | 54k | 22k (0.41×) |
| new-app-from-csv | 71k (0.02×) | 4.4M | 588k (0.13×) |
| share-via-url | 11k (0.13×) | 89k | 81k (0.92×) |

no-skill cheaper than baseline on 8/8 tasks; scripts-only cheaper than baseline on 8/8 tasks.

### Complex tasks: the shipped skill, and the skill with the scripts

6 tasks, 3 runs each; runs per variant: baseline 18, baseline-scripts 18.

#### 1. Quality

| Variant | Runs fully working | Functional | Codified guidance | Held-out guidance | ty_check |
|---|---|---|---|---|---|
| baseline | 16/18 (89%) | 136/138 (99%) | 67/69 (97%) | 61/66 (92%) | 18/18 (100%) |
| baseline-scripts | 18/18 (100%) | 138/138 (100%) | 67/69 (97%) | 60/66 (91%) | 18/18 (100%) |

Every check that failed in some run, and in how many runs of each variant:

| Task | Check | Kind | baseline | baseline-scripts |
|---|---|---|---|---|
| bi-dashboard | `chart_alt_text` | codified | 1/3 | 2/3 |
| bi-dashboard | `card_header_actions` | held out | 1/3 | 1/3 |
| catalog-editor | `price_limit_in_column_config` | held out |  | 1/3 |
| heavy-report | `filter_change_fast` | functional | 1/3 |  |
| heavy-report | `cache_with_limit` | codified | 1/3 |  |
| heavy-report | `lazy_sections` | held out | 1/3 | 1/3 |
| heavy-report | `skeletons_for_slow_elements` | held out | 3/3 | 3/3 |
| legacy-multipage | `currency_setting_reaches_sales` | functional | 1/3 |  |

#### 2. Cost

Median tokens per run, per task, and the ratio to baseline:

| Task | baseline | baseline-scripts |
|---|---|---|
| bi-dashboard | 1.3M | 830k (0.65×) |
| brand-restyle | 1.2M | 432k (0.37×) |
| catalog-editor | 341k | 269k (0.79×) |
| heavy-report | 279k | 185k (0.66×) |
| legacy-multipage | 1.9M | 1.7M (0.88×) |
| support-chat | 967k | 307k (0.32×) |

baseline-scripts cheaper than baseline on 6/6 tasks.

## qwen/qwen4-35b-a3b

### Simple tasks: no skill, the shipped skill, and the scripts alone

8 tasks, 3 runs each; runs per variant: no-skill 24, baseline 24, scripts-only 24.

#### 1. Quality

| Variant | Runs fully working | Functional | Codified guidance | Held-out guidance | ty_check |
|---|---|---|---|---|---|
| no-skill | 18/24 (75%) | 59/69 (86%) | 9/30 (30%) | 20/24 (83%) | 19/24 (79%) |
| baseline | 24/24 (100%) | 69/69 (100%) | 24/30 (80%) | 24/24 (100%) | 24/24 (100%) |
| scripts-only | 21/24 (88%) | 66/69 (96%) | 26/30 (87%) | 21/24 (88%) | 24/24 (100%) |

Every check that failed in some run, and in how many runs of each variant:

| Task | Check | Kind | no-skill | baseline | scripts-only |
|---|---|---|---|---|---|
| add-feature-legacy | `chart_alt_text` | codified | 3/3 | 2/3 |  |
| add-feature-legacy | `echarts_for_new_chart` | codified | 3/3 | 3/3 | 2/3 |
| add-feature-legacy | `no_new_use_container_width` | codified | 3/3 |  |  |
| add-feature-legacy | `pills_or_segmented_for_categories` | held out | 3/3 |  | 3/3 |
| chat-over-data | `write_stream` | held out | 1/3 |  |  |
| lost-items | `app_runs` | functional | 2/3 |  |  |
| lost-items | `items_kept_after_adding` | functional | 2/3 |  |  |
| lost-items | `items_kept_after_toggle` | functional | 2/3 |  |  |
| lost-items | `ty_check` | ty | 2/3 |  |  |
| many-customers | `max_widget_options` | functional | 3/3 |  | 3/3 |
| nested-button | `confirm_deletes_report` | functional | 1/3 |  |  |
| new-app-from-csv | `chart_alt_text` | codified | 3/3 | 1/3 | 1/3 |
| new-app-from-csv | `echarts_for_charts` | codified | 3/3 |  |  |
| new-app-from-csv | `no_horizontal_radio` | codified | 2/3 |  |  |
| new-app-from-csv | `no_use_container_width` | codified | 1/3 |  |  |
| new-app-from-csv | `ty_check` | ty | 3/3 |  |  |
| share-via-url | `url_sync_with_bind` | codified | 3/3 |  | 1/3 |

#### 2. Cost

Median tokens per run, per task, and the ratio to baseline:

| Task | no-skill | baseline | scripts-only |
|---|---|---|---|
| add-feature-legacy | 22k (0.16×) | 139k | 97k (0.70×) |
| auto-refresh | 22k (0.04×) | 538k | 30k (0.06×) |
| chat-over-data | 10k (0.07×) | 140k | 29k (0.21×) |
| lost-items | 15k (0.05×) | 294k | 38k (0.13×) |
| many-customers | 65k (0.21×) | 308k | 38k (0.12×) |
| nested-button | 11k (0.03×) | 325k | 25k (0.08×) |
| new-app-from-csv | 39k (0.06×) | 675k | 113k (0.17×) |
| share-via-url | 14k (0.08×) | 174k | 69k (0.40×) |

no-skill cheaper than baseline on 8/8 tasks; scripts-only cheaper than baseline on 8/8 tasks.

### Complex tasks: the shipped skill, and the skill with the scripts

6 tasks, 3 runs each; runs per variant: baseline 18, baseline-scripts 18.

#### 1. Quality

| Variant | Runs fully working | Functional | Codified guidance | Held-out guidance | ty_check |
|---|---|---|---|---|---|
| baseline | 18/18 (100%) | 138/138 (100%) | 65/69 (94%) | 59/66 (89%) | 18/18 (100%) |
| baseline-scripts | 18/18 (100%) | 138/138 (100%) | 63/69 (91%) | 58/66 (88%) | 18/18 (100%) |

Every check that failed in some run, and in how many runs of each variant:

| Task | Check | Kind | baseline | baseline-scripts |
|---|---|---|---|---|
| bi-dashboard | `chart_alt_text` | codified | 1/3 | 1/3 |
| bi-dashboard | `card_header_actions` | held out | 1/3 | 1/3 |
| brand-restyle | `chart_alt_text` | codified |  | 1/3 |
| catalog-editor | `price_limit_in_column_config` | held out | 2/3 | 3/3 |
| heavy-report | `cache_with_limit` | codified | 1/3 |  |
| heavy-report | `skeletons_for_slow_elements` | held out | 2/3 | 3/3 |
| legacy-multipage | `no_custom_css` | codified | 1/3 | 3/3 |
| legacy-multipage | `currency_with_persist_state` | held out | 2/3 | 1/3 |
| support-chat | `no_emoji_in_title` | codified | 1/3 | 1/3 |

#### 2. Cost

Median tokens per run, per task, and the ratio to baseline:

| Task | baseline | baseline-scripts |
|---|---|---|
| bi-dashboard | 1.3M | 684k (0.51×) |
| brand-restyle | 492k | 290k (0.59×) |
| catalog-editor | 346k | 286k (0.83×) |
| heavy-report | 381k | 240k (0.63×) |
| legacy-multipage | 2.1M | 1.3M (0.60×) |
| support-chat | 916k | 167k (0.18×) |

baseline-scripts cheaper than baseline on 6/6 tasks.
