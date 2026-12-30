# News analysis: from a folder of stories to a table

You have a folder of news stories and need the same facts from each one. This script asks every story the same questions and fills a table with quotes from the text.

The example is funding news: who raised money, in which rounds, how much and from whom. The script itself knows nothing about funding. For other news, or for contracts and tickets, change the questions and keep the script.

## Run it

```bash
export INOLA_API_KEY=...
pip install git+https://github.com/inola-ai/sdk-python
python analyze.py examples/funding examples/funding/documents --unnamed "new funding round"
```

There are two sample stories, both made up. One is about a company that raised two rounds, the other is about a price increase and is skipped. The result:

| company | valuation | item | amount | leads |
|---|---|---|---|---|
| Larkfield | $210 million | seed | $9 million | Northgate Ventures |
| Larkfield | $210 million | Series A | $33 million | Halden Partners |

The full table is in [examples/funding/table.csv](examples/funding/table.csv).

## How it works

1. `document.json` is a questionnaire. `infer_many` asks it about every document.
2. One of its questions lists the things a document describes. Here it is the names of the funding rounds.
3. `item.json` is asked about each of them. The name goes into the question: "Who led the {item}?" becomes "Who led the Series A?" All rounds of a story go in one request.

A story can say "raised $20 million" and never name the round. Then the script asks about the name you give in `--unnamed`.

That makes at most two requests per document.

## Use your own questions

Make a folder with the same two files:

- `document.json`: the facts you need once per document. `relevant` is a yes-or-no question that drops the documents you don't need. `items` lists what the document describes: rounds, fees, people, products.
- `item.json`: the facts you need about each item.

Your documents are `.txt` files, one document each. Convert a PDF or a web page to text first.

## Check before you rely on it

- `not stated` means the model found no answer in the text. Read a sample of these documents yourself, because it can miss one.
- An answer with several parts can come back incomplete. In the sample, two firms led the seed round and the table shows one. Lower `KEEP` to see weaker quotes.
- `NOT_STATED`, `KEEP` and `KEEP_ITEM` in the script decide which quotes reach the table. They were chosen on funding news. Try them on your own documents.
- Every quote has a position in the text: `span.start` and `span.end`. Save them if someone has to check the source.
