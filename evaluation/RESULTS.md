# Classifier Evaluation

We evaluated Gemini and a keyword baseline on 40 fictional patient comments (IDs 001–040), with 10 examples in each of the four sentiment categories. The keyword baseline uses case-insensitive keyword and phrase matching. The Gemini scores use the Streamlit export from the run on comments 001–040.

| Metric | Gemini | Keyword baseline |
| --- | ---: | ---: |
| Successful classifications | 40/40 (100%) | 40/40 (100%) |
| Exact topic-set accuracy | 35/40 (87.5%) | 27/40 (67.5%) |
| Sentiment accuracy | 40/40 (100%) | 18/40 (45.0%) |
| Both topic set and sentiment correct | 35/40 (87.5%) | 12/40 (30.0%) |
| Topic micro-F1 | 93.6% | 71.9% |

An exact topic match requires every expected topic with no extra labels. Gemini added `wait_times` to three comments about getting an appointment (002, 004, 008). It also added `staff_communication` to a billing comment (025) and missed `scheduling` in a multi-topic comment (040). Gemini correctly labeled the sarcastic waiting-room complaint (014) as negative. The keyword baseline labeled it positive.

These results describe performance on this fictional test set. Performance on real patient feedback remains unmeasured.

## Reproduce the scores

From the project's `evaluation/` folder, run:

```bash
python3 score_feedback.py --gemini-export gemini_dashboard_export.csv
```

The command uses `evaluation_comments.csv` for the expected labels. It prints both models' scores and generates `gemini_predictions.csv` and `keyword_predictions.csv`.

To run Gemini again, upload `evaluation_feedback.csv` to Streamlit and click **Analyze comments**. Clear the search box, set both filters to **All**, and download all 40 rows using **Download displayed comments**. Use the new export path in place of `gemini_dashboard_export.csv` when scoring.
