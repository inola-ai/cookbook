# News analysis: from a folder of stories to a table

You have a folder of news stories and need the same facts from each one. This script asks every story the same questions and fills a table with quotes from the text.

The example is funding news: who raised money, in which rounds and how much. The script itself knows nothing about funding. For other news, or for contracts and tickets, change the questions and keep the script.

## Run it

```bash
export INOLA_API_KEY=...
pip install git+https://github.com/inola-ai/sdk-python
python analyze.py examples/funding examples/funding/documents --unnamed "new funding round" \
    --single company raised based valuation use_of_money amount
```

There are two sample stories, both made up. One is about a company that raised two rounds, the other is about a price increase and is skipped. The result:

| company | raised | valuation | item | amount |
|---|---|---|---|---|
| Larkfield | $42 million | $210 million | seed | $9 million |
| Larkfield | $42 million | $210 million | Series A | $33 million |

The full table is in [examples/funding/table.csv](examples/funding/table.csv).

## How it works

1. `document.json` is a questionnaire. `infer_many` asks it about every document.
2. One of its questions lists the things a document describes. Here it is the names of the funding rounds.
3. `item.json` is asked about each of them. The name goes into the question: "How much money was raised in the {item}?" becomes "How much money was raised in the Series A?" All rounds of a story go in one request.

A story can say "raised $20 million" and never name the round. Then the script asks about the name you give in `--unnamed`.

Some questions have one answer, such as the amount of a round. Name them in `--single` and the table keeps only the best quote. Other cells can hold several quotes, separated by `;`.

That makes at most two requests per document.

## Use your own questions

Make a folder with the same two files:

- `document.json`: the facts you need once per document. Yes-or-no questions choose the documents: a document stays if the answer is yes, or no when the name of the question starts with `not_`. The example uses three: is there a new round, is the deal not final yet, does the company get the money. `items` lists what the document describes: rounds, fees, people, products.
- `item.json`: the facts you need about each item.

Keep a total in `document.json` and its parts in `item.json`. A story can give the total and never say how it is split. In the example `raised` is the total and `amount` belongs to one round.

Say in the question what kind of answer you expect. "Who raised the money?" can return an investor, "Which company raised the money?" returns the company.

Your documents are `.txt` files, one document each. Convert a PDF or a web page to text first.

## Read the result

- Every quote has a position in the text: `span.start` and `span.end`. Save them to link a cell to its place in the source.
- `not stated` means the model found no answer in the text.
- `NOT_STATED`, `KEEP` and `KEEP_ITEM` in the script decide which quotes reach the table. The values were chosen on funding news. Tune them on a sample of your own documents: a lower `KEEP` shows more quotes per cell.
