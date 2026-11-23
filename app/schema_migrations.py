"""Additive, idempotent migration for existing SQLite installations."""
from sqlalchemy import inspect

def upgrade_requirement_specification(engine):
    if engine.dialect.name != "sqlite":
        return
    with engine.begin() as connection:
        if inspect(connection).has_table('requirement_clarification'):
            clarification_columns = {c['name'] for c in inspect(connection).get_columns('requirement_clarification')}
            if 'correction_of_id' not in clarification_columns:
                connection.exec_driver_sql('ALTER TABLE requirement_clarification ADD COLUMN correction_of_id INTEGER')
        columns = {column["name"] for column in inspect(connection).get_columns("requirement")}
        if "specification" not in columns:
            connection.exec_driver_sql("ALTER TABLE requirement ADD COLUMN specification TEXT")
        if 'retained_evidence' not in columns:
            connection.exec_driver_sql('ALTER TABLE requirement ADD COLUMN retained_evidence TEXT')
        if inspect(connection).has_table('interview'):
            columns = {column['name'] for column in inspect(connection).get_columns('interview')}
            if 'original_transcription' not in columns:
                connection.exec_driver_sql('ALTER TABLE interview ADD COLUMN original_transcription TEXT')
            if 'corrected_transcription' not in columns:
                connection.exec_driver_sql('ALTER TABLE interview ADD COLUMN corrected_transcription TEXT')
