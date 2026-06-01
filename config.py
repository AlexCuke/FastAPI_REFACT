#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import psycopg2

# Параметры подключения (из вашего основного скрипта)
DB_PARAMS = {
    'host': 'localhost',
    'port': 5432,
    'dbname': 'mydb',
    'user': 'postgres',
    'password': 'sa'
}

# Список заголовков (ключей) для добавления
HEADERS_TO_ADD = [
    "careCase.lastName",
    "careCase.firstName",
    "careCase.secondName",
    "careCase.careCaseId",
    "careCase.actualPatientId",
    "careCase.arrivalTime",
    "careCase.birthDate",
    "careCase.channelCode",
    "careCase.departmentId",
    "careCase.departmentName",
    "careCase.genderCode",
    "careCase.genderName",
    "careCase.hospitalizationDate",
    "careCase.oms",
    "careCase.snils",
    "careCase.statusCode",
    "careCase.timeCommitted",
    "careCase.typeOfPaymentCode",
    "careCase.typeOfPaymentName",
    "careCase.unidentified",
    "careCase.updated",
    "entityId",
    "hospitalCard.fullNumber",
    "hospitalCard.id",
    "hospitalCard.number",
    "hospitalCard.postfix",
    "hospitalCard.statusCode",
    "hospitalCard.timeCommitted",
    "hospitalCard.updated",
    "patientMovement.departmentId",
    "patientMovement.departmentName",
    "patientMovement.doctorId",
    "patientMovement.doctorName",
    "patientMovement.firstMovement",
    "patientMovement.placementDate",
    "patientMovement.timeCommitted",
    "patientMovement.updated",
    "patientMovement.wardId",
    "patientMovement.wardName",
    "patientMovement.workplaceId",
    "procedureAssignment.assignedByDate",
    "procedureAssignment.assignmentCode",
    "procedureAssignment.assignmentCompositionUid",
    "procedureAssignment.assignmentDate",
    "procedureAssignment.assignmentId",
    "procedureAssignment.assignmentName",
    "procedureAssignment.assignmentStatus",
    "procedureAssignment.careCaseId",
    "procedureAssignment.cito",
    "procedureAssignment.dayTimePeriod",
    "procedureAssignment.doctorName",
    "procedureAssignment.isChecked",
    "procedureAssignment.isDoctor",
    "procedureAssignment.patientId",
    "procedureAssignment.planningDate",
    "procedureAssignment.procedureCode",
    "procedureAssignment.procedureStatus",
    "procedureAssignment.signDate",
    "procedureAssignment.status",
    "procedureAssignment.timeCommitted",
    "procedureAssignment.updated",
    "procedureAssignment.workplaceId",
    "procedureAssignment.effectArea"
]

def add_headers_to_sort_headers(filenames=["index_final", "index.csv"]):
    """
    Добавляет заголовки в таблицу sort_headers для указанных filename.
    """
    conn = psycopg2.connect(**DB_PARAMS)
    cur = conn.cursor()

    # Убеждаемся, что таблица sort_headers существует (совместимо с ранее созданной)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS sort_headers (
            id SERIAL PRIMARY KEY,
            filename TEXT NOT NULL,
            header TEXT NOT NULL,
            UNIQUE(filename, header)
        )
    """)

    # Вставляем заголовки для каждого filename
    total_inserted = 0
    for fn in filenames:
        for header in HEADERS_TO_ADD:
            cur.execute("""
                INSERT INTO sort_headers (filename, header)
                VALUES (%s, %s)
                ON CONFLICT (filename, header) DO NOTHING
            """, (fn, header))
            if cur.rowcount == 1:
                total_inserted += 1
        print(f"Для filename = '{fn}' обработано {len(HEADERS_TO_ADD)} заголовков (дубликаты пропущены).")

    conn.commit()
    cur.close()
    conn.close()

    print(f"✅ Таблица 'sort_headers' дополнена. Всего добавлено новых записей: {total_inserted}.")

if __name__ == "__main__":
    add_headers_to_sort_headers()