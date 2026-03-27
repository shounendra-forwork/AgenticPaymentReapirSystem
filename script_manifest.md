# PRS Fresh: Script Manifest

This table tracks the purpose and status of all scripts within the `PRS_Fresh` project.

| Script Name | Category | Stage | Purpose |
| :--- | :--- | :--- | :--- |
| `db/connection.py` | Database | Core | Oracle connectivity wrapper using `oracledb` and `.env` credentials. |
| `setup_schema.py` | Database | Setup | DDL script to drop and recreate the 13-table Medallion-style schema. |
| `seed_golden_data.py` | Data | Initialization | Populates GLD Tables with mock payment cases and deliberate defects. |
| `app/services/data_service.py` | Logic | Core | Contains business logic for `GLD -> SRC` reset and `SRC -> STG` validation. |
| `app/services/llm_service.py` | Service | Phase 2 | Encapsulates OpenAI API for exception classification and planning. |
| `app/services/telegram_service.py` | Service | Phase 3 | Handles outgoing Telegram notifications with inline buttons. |
| `app/services/telegram_bot_poller.py` | Service | Phase 3 | Background service listening for remote human approvals from Telegram. |
| `app/agents/orchestrator.py` | Agent | Phase 2/3 | Orchestrates OpenAI-driven repair logic and HITL state transitions. |
| `app.py` | UI | Presentation | Main Streamlit dashboard with integrated AI Repair Hub and Remote Poller status. |
| `test_flow.py` | Logic | Testing | Headless verification of the Reset and Validation pipeline. |

---
*Last Updated: 2026-03-19*
