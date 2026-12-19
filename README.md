# Olist AI Analyst Copilot

An AI-powered business analytics application built using Python, DuckDB, SQL, Streamlit, and Gemini. It transforms raw e-commerce data into reliable business insights, supports natural-language analytical questions, and generates automated business reports.

**Live Application:** [Olist AI Analyst Copilot](https://olist-ai-analyst-thgtuq7zs3qzjbhjdhb4ap.streamlit.app/)

**GitHub Repository:** [subhashith2-bit/olist-ai-analyst](https://github.com/subhashith2-bit/olist-ai-analyst)

The project combines data engineering, data quality, business intelligence, statistical analysis, controlled LLM integration, and workflow automation in a practical analytics workflow.

---

## 1. Project Overview

The **Olist AI Analyst Copilot** is an end-to-end analytics project built using the Brazilian Olist e-commerce dataset.

The goal is to simulate how a data analyst works with business data: ingesting raw datasets, cleaning and validating them, building analytical tables, investigating business performance, and communicating findings through interactive dashboards and automated reports.

The project also explores how Large Language Models (LLMs) can assist with analytical questions while keeping SQL execution and numerical calculations controlled and verifiable.

### Key Features

- Automated ingestion of raw CSV datasets into DuckDB.
- Repeatable data-cleaning and analytics pipeline.
- Data quality checks and validation.
- Business-focused analytical tables and KPIs.
- SQL-based business analysis.
- Natural-language-to-SQL functionality.
- SQL query validation and execution guardrails.
- Evaluation benchmark for analytical question answering.
- Statistical anomaly detection using robust statistical methods.
- AI-assisted business report generation.
- Interactive Streamlit application for analytical question answering.
- Dynamic chart selection based on query results.
- Tabular and graphical result views.
- SQL transparency through expandable query displays.
- Refusal handling for unsupported requests.
- Automated monthly reporting using GitHub Actions.
- Deterministic fallback reporting when Gemini is unavailable.

### Technology Stack

| Area | Technologies |
|---|---|
| Programming | Python |
| Data Analysis | Pandas, NumPy |
| Database | DuckDB |
| Querying | SQL |
| SQL Guardrails | SQLGlot |
| Business Intelligence | Power BI |
| Application Interface | Streamlit |
| LLM Integration | Gemini API |
| Testing | Pytest |
| Version Control | Git, GitHub |
| Automation | GitHub Actions |

### Two Main Capabilities

**1. AI Analyst Copilot**

The analytical question-answering layer translates natural-language business questions into SQL, executes queries against approved analytical data, and presents the results through an interactive Streamlit interface.

Its focus is controlled SQL execution, query guardrails, analytical correctness, and transparent result presentation.

**2. Automated Business Reporting**

The reporting layer processes monthly KPIs, detects unusual performance, compares category and state contributions, and generates business-friendly reports.

It uses Gemini for narrative generation, numerical verification to check generated claims, and a deterministic Python fallback when the LLM is unavailable or produces an invalid response.

---

## 2. Business Problem

E-commerce businesses generate large amounts of data across orders, customers, products, payments, sellers, and reviews.

However, raw transactional data is not immediately suitable for business analysis.

Common challenges include:

- Data spread across multiple related tables.
- Duplicate records and missing values.
- Incorrect aggregations caused by one-to-many joins.
- Difficulty identifying meaningful business trends.
- Time-consuming manual reporting.
- Risk of inaccurate results when using LLMs to generate SQL or explain data.

This project addresses these challenges by building a structured analytics pipeline and an AI-assisted analytical layer.

### Business Questions

The project explores questions such as:

- What is the total delivered GMV?
- How many unique customers have placed orders?
- What is the customer repeat purchase rate?
- Which product categories generate the highest GMV?
- Which states contribute the most to business performance?
- How does monthly GMV change over time?
- What percentage of delivered orders arrive late?
- Which months show unusual business performance?
- Which three months generated the highest delivered GMV?

The objective is to turn these questions into reliable, reproducible analytical results.

---

## 3. Dataset

**Dataset:** Brazilian E-Commerce Public Dataset by Olist

**Source:** Kaggle  
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

The dataset contains approximately 100,000 orders from a Brazilian e-commerce marketplace, covering multiple aspects of the order lifecycle.

### Dataset Tables

The project works with nine CSV datasets:

1. Customers
2. Orders
3. Order Items
4. Order Payments
5. Order Reviews
6. Products
7. Sellers
8. Geolocation
9. Product Category Name Translation

### Important Data Considerations

- `customer_id` identifies a customer record associated with an order, while `customer_unique_id` identifies the actual customer across orders.
- Orders can contain multiple items and payment records.
- Joining multiple child tables without aggregation can cause double-counting.
- Not every order represents a completed sale.
- Delivered GMV is calculated using item price plus freight value for delivered orders.
- Monetary values are represented in Brazilian reais (R$).

### Dataset License

Source: Olist Brazilian E-Commerce Public Dataset (Kaggle).

The original Olist dataset is distributed under the **CC BY-NC-SA 4.0** license.

Dataset attribution and license terms should be respected when using or redistributing the data and derived materials.

Raw dataset files and local DuckDB databases are excluded from the Git repository.

---

## 4. System Architecture

The project follows a modular architecture that separates data ingestion, cleaning, analytics, validation, application delivery, and reporting.

### Data Pipeline

```text
                 Olist CSV Dataset
                         |
                         v
                    Load Raw Data
                         |
                         v
                  Raw DuckDB Tables
                         |
                         v
                     Data Cleaning
                         |
                         v
                  Clean DuckDB Tables
                         |
                         v
                Analytics Engineering
                         |
                         v
                 Data Quality Checks
                         |
                         v
                  Serving Database
                         |
              +----------+-----------+
              |                      |
              v                      v
       AI Analyst Layer       Business Reporting
              |                      |
              v                      v
        Natural Language       KPI Analysis
        Question Answering     Anomaly Detection
              |                Category/State Analysis
              v                Gemini Narrative
        SQL Generation                |
              |                       v
              v                Markdown / JSON
        SQL Guardrails               Reports
              |                       ^
              v                       |
        Read-only Execution     GitHub Actions
              |                Monthly Workflow
              v
        Result Validation
              |
              v
        Streamlit Interface
              |
       +------+------+
       |             |
       v             v
    Charts         Data Tables
       |
       v
   Business Insights
```

### Main Pipeline Components

| Component | Responsibility |
|---|---|
| `src/load_raw.py` | Loads raw CSV datasets into DuckDB. |
| `src/clean.py` | Applies cleaning and standardization rules. |
| `src/build_analytics.py` | Builds analytical tables and business metrics. |
| `src/checks.py` | Runs data quality checks. |
| `src/export_serving_db.py` | Exports analytical tables into the serving database. |
| `src/run_pipeline.py` | Executes the complete data pipeline. |
| `src/llm.py` | Handles optional Gemini client initialization and LLM calls. |
| `src/ask_analyst.py` | Handles analytical question answering. |
| `src/query_executor.py` | Executes validated analytical SQL queries. |
| `src/sql_guardrails.py` | Validates SQL queries against execution rules. |
| `app/streamlit_app.py` | Provides the interactive Streamlit application. |
| `app/ui_helpers.py` | Contains interface helpers, result formatting, and chart-selection logic. |
| `report/` | Contains automated business reporting components. |

### Analytical Data Model

The serving database contains analytical tables including:

| Table | Description |
|---|---|
| `fact_orders` | Order-level analytical data. |
| `customer_metrics` | Customer-level metrics. |
| `category_metrics` | Product category performance. |
| `monthly_kpis` | Monthly business KPIs. |
| `monthly_category_gmv` | Monthly category-level GMV. |
| `monthly_state_gmv` | Monthly state-level GMV. |

These tables provide a structured foundation for business analysis and reporting.

---

## 5. Streamlit Application

**Live Application:** https://olist-ai-analyst-thgtuq7zs3qzjbhjdhb4ap.streamlit.app/

The Streamlit application provides an interactive interface for asking business questions and exploring analytical results without manually writing SQL.

### Application Features

**1. Natural-Language Question Answering**

Users can ask questions about orders, delivered GMV, categories, customers, and delivery performance using natural language.

**2. Dynamic Visualizations**

The application selects an appropriate visualization based on the returned data.

- Line charts for time-series trends, such as monthly delivered GMV.
- Horizontal bar charts for ranked results, such as the three months with the highest delivered GMV.
- Data tables for inspecting exact numerical results.

**3. Chart and Data Views**

Users can switch between graphical visualizations and tabular results.

This provides both a high-level overview and access to the underlying values.

**4. SQL Transparency**

The generated SQL query is available through an expandable section titled "SQL behind this answer".

This allows users to inspect the query used to produce the result.

**5. SQL Guardrails**

Before execution, queries are checked against defined restrictions.

The application uses read-only database access and restricts queries to approved analytical tables and permitted SQL operations.

**6. Refusal Handling**

Unsupported requests and attempts to access unavailable or restricted information receive a controlled refusal message instead of being presented as successful analytical results.

**7. Result Formatting**

The interface presents analytical outputs using business-friendly headings, formatted Brazilian-real currency values, and appropriate chart labels.

### Example Analytical Questions

```text
Show delivered GMV by month

Which three months had the highest delivered GMV?

What is the total number of delivered orders?

Which product categories generate the highest GMV?

Show the customer repeat purchase rate.
```

### Example: Top Three Months by Delivered GMV

The application returns the following ranked results:

| Month | Delivered GMV |
|---|---:|
| November 2017 | R$ 1,153,364.20 |
| April 2018 | R$ 1,132,878.93 |
| May 2018 | R$ 1,128,774.52 |

The application displays this ranked result using a horizontal bar chart while retaining the underlying result values in the Data view.

### Application Validation

The following application behaviours have been verified locally:

- Normal business questions return analytical results.
- Monthly GMV trends display as line charts.
- Top-three GMV results display as horizontal bar charts.
- Chart and Data views work correctly.
- Generated SQL is displayed correctly.
- Unsupported requests produce refusal messages.
- Sensitive information and unnecessary backend diagnostics are not exposed in the user interface.

---

## 6. Results and Key Findings

The project has produced the following validated analytical results.

### Business Metrics

| Metric | Result |
|---|---:|
| Total orders | 99,441 |
| Unique customers | 96,096 |
| Delivered orders | 96,478 |
| Delivered GMV | R$ 15,419,773.75 |
| Total payment value | R$ 16,008,872.12 |
| Eligible customers for repeat analysis | 95,560 |
| Repeat customers | 2,924 |
| Customer repeat rate | 3.06% |
| Late delivery rate | 6.77% |

**Metric definitions and considerations:**

- Delivered GMV includes item price and freight value for delivered orders.
- Repeat purchase rate uses customers with at least one non-canceled order as the eligible population. Repeat customers have at least two non-canceled orders.
- Late delivery rate is calculated using delivered orders with valid delivery dates.
- Payment totals and GMV are different metrics and should not be treated as interchangeable.

### Data Quality Results

The data quality framework includes checks for:

- Duplicate records.
- Missing values.
- Referential integrity.
- Invalid date relationships.
- Missing order items.
- Payment inconsistencies.
- Unexpected values in important business columns.

The latest recorded validation run reported:

| Result | Count |
|---|---:|
| Total checks | 57 |
| Passed | 55 |
| Warnings | 2 |
| Failed | 0 |

Warnings are retained for investigation rather than silently modifying potentially meaningful source data.

### SQL Evaluation Benchmark

A benchmark was created to evaluate analytical question answering.

| Evaluation Detail | Result |
|---|---:|
| Total benchmark questions | 24 |
| Development questions | 12 |
| Holdout questions | 12 |
| SQL reference questions | 17 |
| Original strict exact-result accuracy | 29.41% |
| Corrected order-aware semantic accuracy | 88.24% |

The corrected scoring approach evaluates returned values while allowing additional values where appropriate and checking order when the question requires it.

The strict and corrected scores represent different evaluation criteria and should not be interpreted as interchangeable metrics.

The benchmark highlights why SQL result validation must consider more than whether a query executes successfully. Ranking, ordering, and semantic correctness can all affect the reliability of an analytical answer.

### Automated Business Reporting

The project includes an automated reporting pipeline that detects unusual monthly GMV performance and generates business-friendly reports.

The monthly report includes:

- Monthly KPI scorecards.
- Month-over-month and year-over-year comparisons.
- Trailing three-month averages.
- Delivered GMV decomposition into order-volume and AOV effects.
- Top category and state contributors to GMV changes.
- Low-volume and partial-month warnings.
- Statistical anomaly detection with historical baseline metadata.

### Anomaly Detection Methodology

The anomaly detection system uses:

- A six-month historical baseline.
- Robust Z-score calculation using median and median absolute deviation.
- An anomaly threshold of 3.5.
- Exclusion of partial and low-volume months from baseline selection.
- A minimum of six eligible historical observations.

### Example Finding: November 2017

The historical analysis identified November 2017 as an unusual GMV month.

| Metric | Result |
|---|---:|
| Delivered GMV | R$ 1,153,364.20 |
| Historical median GMV | R$ 606,341.88 |
| Robust Z-score | 5.48 |

The reporting system also identifies category-level and state-level contributions to the GMV change.

For example, São Paulo (SP) was the largest state-level contributor in the generated report, accounting for 37.56% of the GMV change.

Gemini generates the business narrative from verified analytical facts. The generated narrative is checked for unsupported numerical claims, with a deterministic fallback available if the LLM fails.

### Reporting Reliability and Validation

The reporting pipeline was validated locally and through GitHub Actions.

- **Gemini success:** Generates an AI-assisted business narrative from verified analytical facts.
- **Gemini failure:** Automatically switches to a deterministic Python template.
- **Numerical verification:** Checks generated narratives for unsupported numerical claims.
- **Retry and fallback:** Invalid generated narratives can be retried before using the deterministic fallback.
- **Automated testing:** The latest local test run completed with 103 passing tests.
- **Cloud execution:** The reporting workflow was successfully executed manually through GitHub Actions.
- **Failure scenario:** The Gemini failure scenario was tested, and the workflow completed successfully using the deterministic fallback.

The scheduled workflow is configured, but its first scheduled execution has not yet been observed.

---

## 7. How to Run

### Prerequisites

- Python 3.12
- Git
- Kaggle account and API access
- Gemini API key (optional, for AI-generated reporting narratives)

### 1. Clone the Repository

```bash
git clone https://github.com/subhashith2-bit/olist-ai-analyst.git

cd olist-ai-analyst
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\activate
```

### 3. Install Dependencies

```bash
python -m pip install --upgrade pip

pip install -r requirements.txt
```

### 4. Download the Dataset

Configure Kaggle API authentication using your own credentials.

Download and extract the dataset:

```bash
mkdir data/raw

kaggle datasets download -d olistbr/brazilian-ecommerce -p data/raw --unzip
```

The raw directory should contain the nine expected CSV files.

### 5. Run the Complete Data Pipeline

From the project root:

```bash
python src/run_pipeline.py
```

This executes:

1. Raw data ingestion.
2. Data cleaning.
3. Analytics table creation.
4. Data quality validation.
5. Serving database export.

### 6. Run the Streamlit Application

From the project root:

```bash
streamlit run app/streamlit_app.py
```

Open the local URL displayed in your terminal to access the application.

### 7. Generate the Monthly KPI Report

Configure the optional Gemini API key in your local environment.

Reporting configuration:

`report/config.yaml`

Generate the report using the latest complete month available in the dataset:

```bash
python -m report.make_report
```

To generate a report using a specific month:

```bash
python -m report.make_report --as-of 2017-11
```

The `--as-of` argument accepts a month in `YYYY-MM` format. Partial months and months outside the available dataset are rejected.

The default reporting cutoff is selected from the latest complete month in the dataset, rather than the current system date.

Generated reports:

- `reports/monthly_kpi_report.md`
- `reports/monthly_kpi_report.json`

### Sample Reports

- [November 2017 — Anomaly detected](reports/samples/november_2017.md)
- [September 2018 — Low-volume month](reports/samples/september_2018.md)

### 8. Run Automated Tests

```bash
python -m pytest tests/ -v
```

The latest recorded local test run completed with:

**103 passed.**

### Automated Monthly Execution

The project includes a GitHub Actions workflow for automated monthly KPI reporting.

The workflow:

1. Downloads the Olist dataset from Kaggle.
2. Rebuilds the analytics database.
3. Runs the monthly reporting pipeline.
4. Generates Markdown and JSON reports.
5. Adds the report content to the workflow summary.
6. Uploads the reports as downloadable workflow artifacts.

**Schedule:** The workflow is configured to run monthly on the 1st at 03:00 UTC (08:30 AM IST).

Manual execution is also available through GitHub Actions using `workflow_dispatch`.

The workflow has been successfully tested through manual cloud executions. These tests validated dataset download, pipeline execution, report generation, Gemini narrative generation, deterministic fallback, and artifact upload.

The scheduled workflow is configured, but its first scheduled execution has not yet been observed. A successful manual run validates the workflow steps but does not prove that the scheduled trigger has fired.

Kaggle and Gemini credentials are stored as GitHub repository secrets rather than committed to the repository.

Generated reports are uploaded as workflow artifacts with a configured retention period of 30 days.

---

## 8. Data Quality Approach

Data quality is treated as an important part of the analytics process rather than an optional final step.

The project applies validation at different stages of the pipeline.

### Key Validation Areas

**1. Uniqueness**

- Verify expected table grain.
- Identify duplicate identifiers.
- Ensure order-level tables contain the expected number of unique orders.

**2. Completeness**

- Identify missing values in important columns.
- Investigate orders without associated items.
- Handle missing product categories using an explicit placeholder.

**3. Referential Integrity**

- Check relationships between orders, customers, products, payments, and order items.
- Identify records without matching parent records.

**4. Business Logic Validation**

- Check delivery and purchase date relationships.
- Validate order status assumptions.
- Exclude inappropriate order statuses from delivered sales calculations.

**5. Aggregation Validation**

- Aggregate one-to-many tables before joining them.
- Reconcile payment totals.
- Verify that category and state GMV aggregations agree with the relevant overall GMV.

The pipeline reports warnings and failures separately so that potential data issues remain visible.

---

## 9. SQL Security and Execution Guardrails

The AI Analyst Copilot uses a controlled SQL execution workflow to reduce the risks associated with LLM-generated SQL.

### Key Controls

- Only a single permitted SELECT statement is accepted.
- Queries are restricted to approved analytical tables.
- Destructive SQL operations are rejected.
- Unsupported SQL operations and potentially unsafe functions are restricted.
- Unrestricted external file access is disabled.
- Read-only database execution is used.
- Query execution has a row limit.
- Query execution has a timeout.
- SQL validation is performed before execution.

The approved analytical tables include:

- `monthly_kpis`
- `category_metrics`
- `customer_metrics`
- `fact_orders`

The application also handles unsupported requests through a controlled refusal mechanism instead of executing unsafe or inappropriate SQL.

These controls reduce specific SQL execution risks but do not guarantee that every generated query is analytically correct.

---

## 10. Limitations

The project has several limitations that should be considered when interpreting its outputs.

### Dataset Limitations

- The Olist dataset is historical rather than a live business data feed.
- The dataset represents a specific Brazilian e-commerce marketplace.
- Findings should not automatically be generalized to other businesses or markets.

### Analytical Limitations

- Business metrics depend on the definitions and filtering rules used.
- Missing or incomplete source data can affect analytical results.
- An anomaly indicates unusual statistical behavior, not necessarily a business problem or opportunity.
- Category and geographic contributions describe observed changes, not proven causes.

### LLM Limitations

- LLM-generated narratives can contain unsupported statements.
- SQL execution success does not guarantee analytical correctness.
- Query guardrails reduce certain risks but do not guarantee that every generated query is meaningful.
- Numerical verification cannot establish the truth of every qualitative statement.
- Gemini availability and API limits can affect AI-generated reporting; deterministic fallback reporting is available.

### Automation Limitations

- Scheduled execution depends on GitHub Actions availability and successful dataset access.
- Reports are based on the historical dataset downloaded during each execution.
- GitHub Actions artifacts are temporary and subject to the configured retention period.
- The scheduled workflow has been manually tested, but its first scheduled execution has not yet been observed.

---

## 11. Future Roadmap

Potential improvements for future development include:

- Expand the analytical question evaluation benchmark.
- Improve SQL generation accuracy and ranking behavior.
- Add more comprehensive SQL guardrails.
- Expand numerical and semantic answer verification.
- Add additional anomaly detection for late delivery, cancellations, and other KPIs.
- Improve report presentation with charts and visual summaries.
- Add more business-focused explanations and recommendations.
- Expand application usability and analytical question coverage.
- Improve automated testing and integration coverage.
- Explore additional analytical use cases.

---

## 12. Author

**Subhashith N.**

GitHub: https://github.com/subhashith2-bit

**Live Application:** https://olist-ai-analyst-thgtuq7zs3qzjbhjdhb4ap.streamlit.app/

---

*This project is developed as a practical portfolio project to demonstrate skills in data analytics, SQL, Python, data engineering, data quality, analytics engineering, AI-assisted analysis, application development, and workflow automation.*