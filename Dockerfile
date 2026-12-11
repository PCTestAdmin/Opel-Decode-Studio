FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY opel_decode ./opel_decode
RUN pip install --no-cache-dir ".[gui]"
COPY app.py cluster_ui.py customizer_ui.py workshop_ui.py menu_studio_ui.py menu_history_ui.py audit_vault_ui.py evidence_ui.py gesture_ui.py flight_recorder_ui.py button_learner_ui.py button_replay_ui.py live_buttons_ui.py opel_center_ui.py personalization_ui.py coding_database_ui.py shortcut_ui.py ./
COPY examples ./examples
COPY .streamlit ./.streamlit
RUN useradd --create-home appuser
USER appuser
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.headless=true"]
