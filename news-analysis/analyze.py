"""Ask a folder of documents the same questions and build a table of quotes.

Usage: python analyze.py QUESTIONS_FOLDER DOCUMENTS_FOLDER [--unnamed NAME] [--out table.csv]

QUESTIONS_FOLDER holds two questionnaires:
  document.json  asked about every document. Two names are special: "relevant" (yes or no) drops a document,
                 "items" lists the things the document describes, such as funding rounds.
  item.json      asked about every item found. "{item}" stands for its name.
"""

import argparse
import csv
import re
from pathlib import Path

from inola_sdk import InolaClient, Questionnaire, QuoteAnswer, QuoteSpan

MODEL = "resolver-mini"
NOT_STATED = 0.5  # at or above this "unsure", the document does not say
KEEP = 0.25  # keep a quote if its confidence is at least this share of the best one
KEEP_ITEM = 0.4  # the same for the list of items: a wrong item adds a wrong row


def quotes(answer: QuoteAnswer, keep: float = KEEP) -> list[str]:
    """Different quotes close to the best one, best first. Empty if the document does not say."""
    if answer.unsure >= NOT_STATED or not answer.spans:
        return []
    best = answer.spans[0].confidence  # spans come with the most confident first
    texts = {s.text.lower(): s.text for s in reversed(answer.spans) if s.confidence >= keep * best}
    # Of "Index" and "Index Ventures" only the longer one stays.
    return [text for low, text in reversed(texts.items()) if not any(low != t and low in t for t in texts)]


def item_names(document: str, answer: QuoteAnswer) -> list[str]:
    """Names of the items. A quote can be the last letter of a name, such as "A" of "Series A": add the word before it."""

    def whole(span: QuoteSpan) -> QuoteSpan:
        before = re.search(r"\w+[ -]$", document[: span.start])
        if len(span.text) > 2 or not before:
            return span
        return span.model_copy(update={"text": before[0] + span.text, "start": before.start()})

    return quotes(answer.model_copy(update={"spans": [whole(s) for s in answer.spans]}), KEEP_ITEM)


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
    parser.add_argument("--unnamed", default="item", help='what to ask about when no item is named, "new funding round"')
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
            items = item_names(documents[name], found.pop("items")) or [args.unnamed]
            row = {"file": name, **cells(found)}
            second = client.infer(documents[name], questions_for(items, about_item), model=MODEL)
            seen = []
            for i, item in enumerate(items):
                facts = cells(second.quotes, f"{i}.")
                if facts in seen:  # the same thing under two names
                    continue
                seen.append(facts)
                # A name that is also a fact, such as "$40M", is not a name.
                table.append({**row, "item": args.unnamed if item in facts.values() else item, **facts})

    columns = list(dict.fromkeys(column for row in table for column in row))
    with args.out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, columns, restval="not stated")
        writer.writeheader()
        writer.writerows(table)
    print(f"{len(documents)} documents, {len(table)} rows in {args.out}")


if __name__ == "__main__":
    main()
