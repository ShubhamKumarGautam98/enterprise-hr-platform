# 📊 Enterprise HR Operations Automation Platform

> Multi-country payroll reconciliation and HR operations automation platform built with Python, Streamlit, and Pandas.

---

## 🌍 Overview

A production-grade HR operations platform built for a company running payroll across **Singapore** and **Indonesia**. The platform replaced a multi-day manual process — it now runs in hours with zero errors on the audit trail.

**Impact:**
- ⏱️ **80% reduction** in manual processing time
- ✅ **Zero audit failures** since deployment
- 🌏 **2 countries** — Singapore & Indonesia
- 📦 **7 functional modules** in a single platform

---

## ✨ Features

| Module | Description |
|---|---|
| 📦 Payroll Reconciliation | Compare expected vs actual payroll, flag variances |
| 👥 Headcount Analytics | Employee count tracking across departments and countries |
| 💰 Cost Reporting | Department-level cost breakdowns with trend analysis |
| 📈 Variance Analysis | Automated variance detection with threshold alerts |
| 🏦 E-Banking Automation | Generate bank payment files in required bank formats |
| 📋 Audit Trail | Immutable timestamped logs of every processing run |
| 📊 Dashboard Overview | Executive summary across all modules |

---

## 🛠️ Tech Stack

| Category | Technology |
|---|---|
| **Language** | Python 3.10+ |
| **UI Framework** | Streamlit |
| **Data Processing** | Pandas |
| **APIs** | REST APIs (banking integration) |
| **Styling** | Custom CSS design system |
| **File Formats** | CSV, Excel (.xlsx) |
| **Deployment** | Streamlit Cloud / VPS |

---

## 🏗️ Architecture

```
hr-ops-platform/
├── app.py                  # Main Streamlit entry point
├── pages/
│   ├── 1_payroll.py        # Payroll reconciliation module
│   ├── 2_headcount.py      # Headcount analytics
│   ├── 3_cost_report.py    # Cost reporting
│   ├── 4_variance.py       # Variance analysis
│   ├── 5_ebanking.py       # E-banking automation
│   ├── 6_audit.py          # Audit trail viewer
│   └── 7_dashboard.py      # Executive dashboard
├── utils/
│   ├── data_loader.py      # File ingestion and validation
│   ├── reconciler.py       # Core reconciliation engine
│   ├── validator.py        # Data validation layer
│   ├── formatter.py        # Output formatting utilities
│   └── logger.py           # Audit trail logging
├── config/
│   ├── singapore.yaml      # Singapore payroll configuration
│   └── indonesia.yaml      # Indonesia payroll configuration
├── styles/
│   └── main.css            # Custom design system
└── requirements.txt
```

---

## 🔄 How Payroll Reconciliation Works

```
Raw Payroll Files (CSV/Excel)
        ↓
Data Validation Layer
(columns, formats, nulls, ranges)
        ↓
Country Configuration Applied
(Singapore / Indonesia rules)
        ↓
Pandas Reconciliation Engine
(full outer merge → variance calculation)
        ↓
Threshold Flagging
(acceptable vs critical variances)
        ↓
Audit Trail Logged
(immutable JSON log entry)
        ↓
Reports Generated
(Excel + PDF output)
```

---

## 🌏 Multi-Country Architecture

Each country has its own configuration file containing:
- Payroll column mappings
- Tax calculation rules
- Currency and exchange rate settings
- Bank payment file format specifications
- Validation thresholds

Adding a new country requires only a new config file — no core code changes.

---

## 🚀 Running Locally

```bash
# Clone the repo
git clone https://github.com/ShubhamKumarGautam98/enterprise-hr-platform.git
cd enterprise-hr-platform

# Install dependencies
pip install -r requirements.txt

# Run the app
streamlit run app.py
```

Opens at [http://localhost:8501](http://localhost:8501)

---

## 📋 Requirements

```
streamlit>=1.35.0
pandas>=2.0.0
openpyxl>=3.1.0
requests>=2.31.0
pyyaml>=6.0
```

---

## 🔒 Security Notes

- No sensitive payroll data is included in this repository
- All sample data uses anonymised test values
- API keys and credentials are managed via environment variables
- Audit logs are append-only — no modification or deletion

---

## 🚀 Future Roadmap

- [ ] Migrate processing layer to FastAPI for concurrent multi-user support
- [ ] Add PostgreSQL for persistent storage replacing file-based logs
- [ ] Add OAuth 2.0 authentication layer
- [ ] Support additional countries (Philippines, Malaysia)
- [ ] Add Celery background jobs for large payroll runs
- [ ] Build React dashboard frontend replacing Streamlit UI

---

## 📬 Contact

**Shubham Kumar** — AI Automation Developer

- 🌐 [Portfolio](https://shubham-kumar.vercel.app)
- 💼 [LinkedIn](https://linkedin.com/in/shubham-kumar-395b89386)
- 📧 shubhamkmmmr@gmail.com

---

<p align="center">Built with ❤️ using Python · Streamlit · Pandas</p>