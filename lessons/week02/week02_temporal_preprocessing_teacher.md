# Week 2 companion teaching notes

## Purpose and timing

Students have completed the Week 2 main lesson before using this companion. Use the sequential-versus-batch comparison when the prediction contract depends on when a measurement arrives. The same comparison also connects the Week 1 work on row identity and axes to the Week 3 choice of features for a prediction.

The worked example and independent practice use synthetic records. The target is binary. A request at or before the target must use only received records. The timed records are a separate example from the official Robot Chasing task. Its official rows are independently shuffled snapshots, with no episode history.

Ask students to distinguish the four times in the input before they run a cell. An event qualifies only if it belongs to the target unit, was observed strictly before the target and was available no later than the request. A record whose availability equals the request is assumed to have been received before the program runs. If a real system uses the same timestamp for events whose order is unknown, require a sequence number or exclude them until the order is known. The function's current convention uses the specified equality.

## Worked example

- A4 uses the three measurements 2, 4 and 6. Its recent value is 6, mean is 4 and population standard deviation is sqrt(8/3). A5 uses 4, 6 and 4, giving mean 14/3 and standard deviation sqrt(8/9). B4 has no observed value. A forward-fill cannot add an original observation to a three-observation window.
- C6 uses 8, since the measurement of 99 observed at 5 arrives at 8. A filter using only observation time returns 99. C7 uses 12 sequentially, since the value observed at 6 is received at 7. Making both requests at 6 keeps C7's recent value at 8. D is processed within its own records. Its recent values are 1 and 7 sequentially, and 1 and 1 in the batch.
- The order-pair V/W has recent 2, mean 2 and standard deviation sqrt(2/3) in both rows. The last difference is -1 versus +1. Ask what operation needs this information and whether a difference or a rate would meet that stated goal.
- Training recent values are 6, 4, missing and 2. Median 4, minimum 2 and maximum 6 come from training rows. With clipping disabled, C6's 8 maps to 1.5 and D6's 1 maps to -0.25. Validation kind green encodes as all zeros with both known columns retained. With one category dropped, the same zero vector may also indicate the dropped known category.
- The fixed score produces [1.5, 2.5, 0, 1.5] in row order. At threshold 1.5, both ties enter together. TP=2, FP=1, TN=1, FN=0 and F1=4/5. ROC corner points in output order are (0,0), (1/2,0), (1/2,1), and (1,1). The main lesson introduces the rank interpretation of AUC.
- The Radar-inspired comparison weights the actual target. Both candidates have denominator 5 + 5, including missed rows. Scores A and B are 1/2 and 4/5 under that rule. The scores by row, 5/6 and 4/6, reverse the ranking. The observed-target weighting here and the equal-robot weighting in the main lesson address different objectives.

## Independent work and feedback

Use the exercises in order. Have students write admissible records and their prediction order before reading numerical feedback.

1. With the two added P measurements, the sequential recent values for P6/P7/P8 are [11, 17, 19]. At request 6, the same targets give [11, 11, 11]. The value 18 observed at 5 arrives at 8, so it contributes to P8's latest three original observations [18, 17, 19], with mean 18 and standard deviation sqrt(2/3). The value 19 is received at 7 but observed at target time, so it is excluded from P7. The observation at 6 received at 7 is included in P7 exactly at the availability boundary. N4 has no value. Q6 has an observed zero. Its later missing entries forward-fill within Q. M4's values [5, 7, 9] give mean 7.
2. Use the original sequential table for the remaining exercises, without the two added timing records. Known training recent values are 9, 9 and 1, so the training median is 9 and the transformed range is determined by 1 and 9. The validation recent values [11, 17, 0, 11] become [5/4, 2, -1/8, 5/4]. The known training category columns are gold and silver. Bronze is [0,0] and gold is [1,0].
3. F1 for thresholds 2, 5/4, -1/8 and -1 is 0, 2/5, 2/3 and 2/3. Fix the higher tied threshold, -1/8. The last two give the same predictions. The score vector and AUC stay fixed when only the threshold changes. A common error is to reuse the highest validation score as evidence from an untouched final test after tuning.
4. Train the encoder on the training category column. Changing only P's observation at 6 from 17 to 25 leaves P6 at 11 and changes P7 from 17 to 25. P7's transformed recent value becomes 3. The original training median, minimum, maximum and categories stay fixed. Fitting on validation would change the information available to the procedure.
5. R8, S8 and U8 have recent values 9, 0 and -1, giving scores 1, -1/8 and -1/4 and predictions +1, +1 and -1. The score equal to the threshold is positive. R8's category is unseen. Preserve label-free input order. This exercise publishes no final test label.

Distinguish observation time from availability when giving feedback. If a reader used only the target time, change the time of receipt while preserving the observed value. If they admitted a measurement at the target, move only its observation by one tick. If predictions changed when only evaluation labels changed, ask the reader to trace exactly where labels enter the code.

## Sources and replay

The practice covers Week 2 preprocessing and feature engineering from the official [KOAI syllabus](https://kitpa.org/koai/syllabus). The examples distinguish the information available to a deployed predictor from whether a row is assigned to training. See the scikit-learn documentation on [data leakage and preprocessing](https://scikit-learn.org/stable/common_pitfalls.html), [lagged features](https://scikit-learn.org/stable/auto_examples/applications/plot_time_series_lagged_features.html), [OneHotEncoder](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.OneHotEncoder.html) and [ROC](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.roc_curve.html). For tasks with different information contracts or weighting, consult the official [Robot Chasing statement](https://github.com/IOAI-official/IOAI-2026/blob/main/Individual-Contest/2_Robot_Chasing/statement.md) and [IOAI 2025 Radar task](https://raw.githubusercontent.com/IOAI-official/IOAI-2025/main/Individual-Contest/Radar/Radar.ipynb).

Run `python -B lessons/week02/validate_week02_temporal_preprocessing.py` from the checkout. Add `--write` with a fresh report path to retain the result. The validator compares distributions, fresh example output and independent numerical controls. Actual student answers, learning and completion time have no observations in this record.
