"""Evaluate the keyword baseline and, optionally, a Gemini dashboard export."""

import argparse
from collections import Counter
import csv
from pathlib import Path
import re

TOPICS = ("scheduling", "wait_times", "staff_communication", "billing", "other")
SENTIMENTS = ("positive", "negative", "neutral", "mixed")
ROOT = Path(__file__).resolve().parent

TOPIC_PATTERNS = {
    "scheduling": r"book\w*|schedul\w*|reschedul\w*|cancel\w*|appointment\w*",
    "wait_times": r"wait\w*|delay\w*|queue\w*|in line",
    "staff_communication": r"explain\w*|communicat\w*|instructions?|questions?|told",
    "billing": r"bill\w*|charg\w*|copays?|refund\w*|invoices?|payment\w*|paid",
}
POSITIVE = r"easy|quick\w*|clear\w*|helpful|great|love|fantastic|nice|relieved|appreciated"
NEGATIVE = r"hard|difficult|confus\w*|wrong|broken|frustrat\w*|headache|freezing|couldn't"


def read_rows(path, extra_columns):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        rows = list(reader)
        required = {"comment_id", "comment_text", *extra_columns}
        if not required.issubset(reader.fieldnames or ()):
            raise ValueError(f"{path.name} must contain {', '.join(sorted(required))}.")
        return rows


def keyword_prediction(comment):
    def matches(pattern):
        return re.search(rf"\b(?:{pattern})\b", comment, flags=re.IGNORECASE)

    topics = {topic for topic, pattern in TOPIC_PATTERNS.items() if matches(pattern)}
    positive = matches(POSITIVE)
    negative = matches(NEGATIVE)
    if positive and negative:
        sentiment = "mixed"
    elif positive:
        sentiment = "positive"
    elif negative:
        sentiment = "negative"
    else:
        sentiment = "neutral"
    return topics or {"other"}, sentiment


def dashboard_predictions(path, reference):
    expected_text = {row["comment_id"]: row["comment_text"] for row in reference}
    predictions = {}
    for row in read_rows(path, ("topics", "sentiment", "status")):
        comment_id = row["comment_id"]
        if comment_id in predictions or expected_text.get(comment_id) != row["comment_text"]:
            raise ValueError(f"Unexpected, duplicate, or changed comment ID {comment_id}.")
        status = row["status"]
        if status == "failed":
            predictions[comment_id] = (set(), "")
            continue
        topics = {topic.strip().replace(" ", "_") for topic in row["topics"].split(",")}
        sentiment = row["sentiment"]
        if (
            status != "success"
            or not topics.issubset(TOPICS)
            or ("other" in topics and len(topics) > 1)
            or sentiment not in SENTIMENTS
        ):
            raise ValueError(f"Invalid classification in the export for {comment_id}.")
        predictions[comment_id] = topics, sentiment
    missing = expected_text.keys() - predictions.keys()
    if missing:
        raise ValueError("Export all comments with search cleared and both filters set to All.")
    return predictions


def safe_ratio(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def score(reference, predictions, name, output):
    topic_counts = {topic: Counter() for topic in TOPICS}
    confusion = Counter()
    topic_correct = sentiment_correct = both_correct = successful = 0
    details = []
    for row in reference:
        comment_id = row["comment_id"]
        expected_topics = set(row["expected_topics"].split("|"))
        expected_sentiment = row["expected_sentiment"]
        topics, sentiment = predictions[comment_id]
        successful += bool(sentiment)
        topic_match = topics == expected_topics
        sentiment_match = sentiment == expected_sentiment
        topic_correct += topic_match
        sentiment_correct += sentiment_match
        both_correct += topic_match and sentiment_match
        confusion[expected_sentiment, sentiment or "failed"] += 1
        for topic in TOPICS:
            counts = topic_counts[topic]
            counts["tp"] += topic in topics and topic in expected_topics
            counts["fp"] += topic in topics and topic not in expected_topics
            counts["fn"] += topic not in topics and topic in expected_topics
        details.append({
            **row,
            "predicted_topics": "|".join(topic for topic in TOPICS if topic in topics),
            "predicted_sentiment": sentiment,
            "status": "success" if sentiment else "failed",
            "topic_exact_match": int(topic_match),
            "sentiment_match": int(sentiment_match),
        })

    total = len(reference)
    print(f"\n{name} ({total} comments)\n")
    for label, count in (
        ("Classified successfully", successful),
        ("Exact topic-set accuracy", topic_correct),
        ("Sentiment accuracy", sentiment_correct),
        ("Both correct", both_correct),
    ):
        print(f"{label}: {count}/{total} ({count / total:.1%})")
    print("\nTopic                  Support  Precision   Recall       F1")
    for topic, counts in [*topic_counts.items(), ("micro-average", sum(topic_counts.values(), Counter()))]:
        tp, fp, fn = (counts[key] for key in ("tp", "fp", "fn"))
        print(f"{topic:22} {tp + fn:7} {safe_ratio(tp, tp + fp):10.1%}"
              f" {safe_ratio(tp, tp + fn):8.1%} {safe_ratio(2 * tp, 2 * tp + fp + fn):8.1%}")
    print("\nSentiment confusion matrix (rows expected, columns predicted)")
    predicted_labels = (*SENTIMENTS, "failed")
    print(f"{'':10}" + "".join(f"{label:>10}" for label in predicted_labels))
    for expected in SENTIMENTS:
        print(f"{expected:10}" + "".join(f"{confusion[expected, pred]:10}" for pred in predicted_labels))

    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(details[0]))
        writer.writeheader()
        writer.writerows(details)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gemini-export", type=Path, help="Full CSV export after dashboard analysis.")
    args = parser.parse_args()
    reference = read_rows(
        ROOT / "evaluation_comments.csv", ("expected_topics", "expected_sentiment")
    )
    baseline = {
        row["comment_id"]: keyword_prediction(row["comment_text"]) for row in reference
    }
    score(reference, baseline, "Keyword baseline", Path("keyword_predictions.csv"))
    if args.gemini_export:
        try:
            gemini = dashboard_predictions(args.gemini_export, reference)
        except (ValueError, OSError) as error:
            parser.error(str(error))
        score(reference, gemini, "Gemini dashboard", Path("gemini_predictions.csv"))


if __name__ == "__main__":
    main()
