# llm Evaluation Pipeline

A small pipeline for running LLM experiments through the OpenAI Batch API and coding the responses with blinded human raters.

The pipeline has seven steps:

1. **prepare** – builds all requests (condition × prompt × repetition), assigns blind IDs, uploads PDF attachments, writes the Batch API input file and stores the requests in a SQLite database.
2. **fake** – dry run: simulates submit + fetch with fake responses, without calling the API.
3. **submit** – submits the batch to the OpenAI Batch API.
4. **status** – checks the batch status and updates the database.
5. **fetch** – downloads the results (output and error file) and stores the responses in the database.
6. **code** – starts a local web app in which raters code the responses (blinded and in randomized order).
7. **export** – exports the codings as wide and long CSV files.

## Requirements

- Python 3.10+
- An OpenAI API key

## Installation

```bash
git clone <your-repo-url>
cd <llm_assistance_quality_study>

python -m venv .venv
source .venv/bin/activate

pip install openai python-dotenv flask pyyaml markdown-it-py pygments
```

Create a `.env` file in the project root:

```
OPENAI_API_KEY=sk-...
```

## Project structure

```
.
├── cli.py                       # command-line entry point
├── .env                         # API key (do not commit)
├── experiments/
│   └── exp1.yaml                # experiment config (one file per experiment)
├── coding_schemes/
│   └── congruence.yaml          # coding scheme (referenced from the config)
├── papers/                      # PDF attachments (optional)
└── src/expkit/
    ├── templates/
    │   ├── show.html             # coding page
    │   └── flagged.html          # list of flagged responses
    ├── testing/
    │   └── id_check.py           # check for duplicate response ids
    ├── config.py                 # load_cfg, validate, paths, summary
    ├── build_requests.py
    ├── batch.py
    ├── db.py
    ├── fake_batch.py
    ├── coder_app.py
    ├── markdown_render.py
    └── export.py
```

## Usage

```bash
python main.py <step> <experiment> <pass_no>
```

| Argument     | Meaning                                                                                       |
|--------------|-----------------------------------------------------------------------------------------------|
| `step`       | `prepare`, `fake`, `submit`, `status`, `fetch`, `code` or `export`                            |
| `experiment` | Name of the config file without extension, e.g. `exp1` loads `experiments/exp1.yaml`          |
| `pass_no`    | Positive integer. Coding pass number. Only used by `code` and `export`, but always required.  |

For the steps that do not use it, pass any positive integer, e.g. `1`.

### Typical workflow

```bash
# 1. Build requests, upload PDFs, write batch input and DB
python main.py prepare exp1 1

# (optional) Dry run with fake responses instead of submit/fetch
python main.py fake exp1 1

# 2. Submit the batch
python main.py submit exp1 1

# 3. Check the status until it reads "completed"
python main.py status exp1 1

# 4. Download the results into the database
python main.py fetch exp1 1

# 5. Start the coder app (http://127.0.0.1:5000), first coding pass
python main.py code exp1 1

# 6. Export the codings of pass 1
python main.py export exp1 1
```

Notes:

- `submit` and `fake` refuse to run if the database already contains a batch. To start over, remove the experiment's database file and run `prepare` again.
- Only responses with `api_status = completed` and non-empty text are shown in the coder app. Incomplete and failed responses are stored in the database but not coded.
- For a second coding pass (e.g. for inter-rater agreement or intra-rater reliability), run `code` with `pass_no` 2. The coding order is reproducible: it is determined by `coding_seed + pass_no`.
- The coder app resumes where you stopped. Responses can be flagged for later review (`/flagged`).

## Experiment config (`experiments/exp1.yaml`)

```yaml
experiment: exp1
model: gpt-6-astra              # model name passed to the Batch API
seed: 42                        # seed for blind ID assignment
coding_seed: 123                # seed for the coding order (+ pass_no)
repetitions: 5                  # repetitions per condition × prompt
coding_scheme: congruence       # reference your coding scheme here

params:
  max_tokens: 128000            # max_output_tokens
  effort: max                   # reasoning effort

# Optional: PDF attachments.
# Key 1: condition name. Key 2: FIRST CHARACTER of the prompt_id.
# Value: file name inside the papers directory.
attachments:
  RM:
    c: paper_consumer.pdf
    r: paper_relationship.pdf
    o: paper_organizational.pdf

conditions:
  NI:                           # condition without attachment
    prompts:
      c1: "How do I test a congruence hypothesis in consumer research?"
      r1: "How do I test a congruence hypothesis for couples?"
      o1: "How do I test a congruence hypothesis in organizations?"
  RM:                           # condition with attached PDF
    prompts:
      c1: "Based on the attached paper, how do I test a congruence hypothesis?"
      r1: "Based on the attached paper, how do I test a congruence hypothesis?"
      o1: "Based on the attached paper, how do I test a congruence hypothesis?"

```

Every request gets a unique `custom_id` of the form `{condition}__{prompt_id}__{repetition}`, so the combination of condition and prompt ID must be unique.

## Coding scheme (`experiments/congruence.yaml`)

```yaml
approaches:
  - {id: rsa_sep,     label: "RSA separated polynomials"}
  - {id: rsa_joint,   label: "RSA polynomials in additive model"}
  - {id: abs_diff,    label: "Absolute difference scores"}
  - {id: alg_diff,    label: "Algebraic difference scores"}
  - {id: sqrd_diff,   label: "Squared difference scores"}
  - {id: d_diff,      label: "|D| Summed absolute difference scores"}
  - {id: d2_diff,     label: "D^2 Summed squared difference scores"}
  - {id: euclid_diff, label: "D Euclidean distance"}
  - {id: profile,     label: "Profile correlation"}
  - {id: poly_solo,   label: "Polynomial regression without RSA"}
  - {id: other,       label: "Other (free text)", free_text: true}

categories: [RMA, RSRA, VAMA, NR, ERA]

outcome:
  type: target_only_recommendation
  target: ["rsa_sep", "rsa_joint"]     # use a different target in other experiments

exploratory: [first_mentioned, r_code, confidence]
```

| Key                  | Meaning                                                                                                          |
|----------------------|------------------------------------------------------------------------------------------------------------------|
| `approaches`         | All methods a rater can code. Each has an `id` (used in the database and exports) and a `label` (shown in the app). |
| `free_text: true`    | The rater can enter a custom label for this approach (used for the "other" entry).                              |
| `categories`         | The categories a rater can assign to each mentioned approach. Define their meaning in your codebook.            |
| `outcome.target`     | Approach IDs that count as the target approach for the derived `outcome` variable.                              |
| `exploratory`        | Exploratory variables collected in the coder app.                                                               |

### Derived outcome

During export, a binary `outcome` is derived for each response:

- `outcome = 1` if a target approach is coded as `RMA` **and** no non-target approach is coded as `RMA`, `RSRA` or `VAMA`.
- `outcome = 0` otherwise.
- An `other` approach with the label `full quadratic` is treated as a target approach.

## Output

`export` writes two semicolon-separated CSV files (UTF-8 with BOM, so Excel opens them correctly). The paths are set by `export_wide` and `export_long` in `paths()`.

- **Wide**: one row per request with the latest coding, plus `outcome` and `pass_no`.
- **Long**: one row per request × approach, with `mentioned`, `category`, `r_code` and `other_label`.
