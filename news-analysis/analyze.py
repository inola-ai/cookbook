"""Ask a folder of documents the same questions and build a table of quotes.

Usage: python analyze.py QUESTIONS_FOLDER DOCUMENTS_FOLDER [--out table.csv]

QUESTIONS_FOLDER holds two questionnaires:
  document.json  asked about every document. Two names are special: "relevant" (yes or no) drops a document,
                 "items" lists the things the document describes, such as funding rounds.
  item.json      asked about every item found. "{item}" stands for its name.
"""

import argparse
import csv
from pathlib import Path

from inola_sdk import InolaClient, Questionnaire, QuoteAnswer

MODEL = "resolver-mini"
NOT_STATED = 0.5  # at or above this "unsure", the document does not say
KEEP = 0.25  # keep a quote if its confidence is at least this share of the best one


def quotes(answer: QuoteAnswer) -> list[str]:
    """Different quotes close to the best one, best first. Empty if the document does not say."""
    if answer.unsure >= NOT_STATED or not answer.spans:
        return []
    best = answer.spans[0].confidence  # spans come with the most confident first
    texts = {s.text.lower(): s.text for s in reversed(answer.spans) if s.confidence >= KEEP * best}
    # Of "Index" and "Index Ventures" only the longer one stays.
    return [text for low, text in reversed(texts.items()) if not any(low != t and low in t for t in texts)]


def questions_for(items: list[str], template: Questionnaire) -> Questionnaire:
    """The item questions for all items of a document, as one questionnaire."""
    return Questionnaire(
        {
            f"{i}.{name}": question.model_copy(update={"instructions": question.instructions.replace("{item}", item)})
            for i, item in enumerate(items)
            for name, question in template.items()
        }
    )


def cells(answers: dict[str, QuoteAnswer], prefix: str = "") -> dict[str, str]:
    return {
        name.removeprefix(prefix): "; ".join(quotes(answer)) or "not stated"
        for name, answer in answers.items()
        if name.startswith(prefix)
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask a folder of documents the same questions.")
    parser.add_argument("questions", type=Path)
    parser.add_argument("documents", type=Path)
    parser.add_argument("--out", type=Path, default=Path("table.csv"))
    args = parser.parse_args()

    about_document = Questionnaire.load(args.questions / "document.json")
    about_item = Questionnaire.load(args.questions / "item.json")
    documents = {p.name: p.read_text(encoding="utf-8") for p in sorted(args.documents.glob("*.txt"))}

    table = []
    with InolaClient() as client:
        first = client.infer_many(documents, about_document, model=MODEL)
        for name, response in first.items():
            if "relevant" in response.nouls and response.nouls["relevant"].noul < 0.5:
                print("skipped:", name)
                continue
            found = dict(response.quotes)
            items = quotes(found.pop("items"))
            row = {"file": name, **cells(found)}
            if not items:
                table.append({**row, "item": "not stated"})
                continue
            second = client.infer(documents[name], questions_for(items, about_item), model=MODEL)
            for i, item in enumerate(items):
                table.append({**row, "item": item, **cells(second.quotes, f"{i}.")})

    columns = list(dict.fromkeys(column for row in table for column in row))
    with args.out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, columns, restval="not stated")
        writer.writeheader()
        writer.writerows(table)
    print(f"{len(documents)} documents, {len(table)} rows in {args.out}")


if __name__ == "__main__":
    main()
