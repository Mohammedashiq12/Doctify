def test_health_endpoint(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
def test_patient_list_requires_authentication(client):
    response = client.get("/api/patients")

    assert response.status_code == 401

def test_invalid_login_returns_401(client):
    response = client.post(
        "/api/auth/login",
        json={"username": "unknown_user", "password": "wrong_password"}
    )

    assert response.status_code == 401

def test_doctor_can_register_patient(client):
    login = client.post(
        "/api/auth/login",
        json={
            "username": "test_doctor",
            "password": "test_password"
        }
    )

    assert login.status_code == 200
    token = login.json()["access_token"]

    response = client.post(
        "/api/patients/register",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "name": "Test Patient",
            "age": 30,
            "language": "en",
            "phone": "9876543210"
        }
    )

    assert response.status_code == 200
    assert response.json()["patient_id"]


def test_patient_registration_requires_authentication(client):
    response = client.post(
        "/api/patients/register",
        json={
            "name": "Test Patient",
            "age": 30,
            "language": "en"
        }
    )

    assert response.status_code == 401


def test_patient_registration_rejects_invalid_age(client):
    login = client.post(
        "/api/auth/login",
        json={
            "username": "test_doctor",
            "password": "test_password"
        }
    )

    token = login.json()["access_token"]

    response = client.post(
        "/api/patients/register",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "name": "Test Patient",
            "age": 0,
            "language": "en"
        }
    )

    assert response.status_code == 422

def test_reception_can_register_patient(client):
    login = client.post(
        "/api/auth/login",
        json={
            "username": "test_reception",
            "password": "test_password"
        }
    )

    assert login.status_code == 200
    token = login.json()["access_token"]

    response = client.post(
        "/api/patients/register",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "name": "Reception Test Patient",
            "age": 25,
            "language": "en"
        }
    )

    assert response.status_code == 200
    assert response.json()["patient_id"]


def test_pharmacy_cannot_register_patient(client):
    login = client.post(
        "/api/auth/login",
        json={
            "username": "test_pharmacy",
            "password": "test_password"
        }
    )

    assert login.status_code == 200
    token = login.json()["access_token"]

    response = client.post(
        "/api/patients/register",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "name": "Unauthorized Patient",
            "age": 30,
            "language": "en"
        }
    )

    assert response.status_code == 403

def test_reception_can_delete_patient(client):
    # Register a patient using the doctor account.
    login = client.post(
        "/api/auth/login",
        json={"username": "test_doctor", "password": "test_password"}
    )
    token = login.json()["access_token"]

    registration = client.post(
        "/api/patients/register",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Patient To Delete", "age": 30, "language": "en"}
    )

    assert registration.status_code == 200
    patient_id = registration.json()["patient_id"]

    # Delete the patient using the reception account.
    login = client.post(
        "/api/auth/login",
        json={"username": "test_reception", "password": "test_password"}
    )
    reception_token = login.json()["access_token"]

    response = client.delete(
        f"/api/patients/{patient_id}",
        headers={"Authorization": f"Bearer {reception_token}"}
    )

    assert response.status_code == 200

def test_doctor_cannot_delete_patient(client):
    # Register a patient.
    login = client.post(
        "/api/auth/login",
        json={"username": "test_doctor", "password": "test_password"}
    )
    token = login.json()["access_token"]

    registration = client.post(
        "/api/patients/register",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Protected Patient", "age": 35, "language": "en"}
    )

    patient_id = registration.json()["patient_id"]

    # Doctor attempts deletion.
    response = client.delete(
        f"/api/patients/{patient_id}",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403

def test_reception_can_delete_all_patients(client):
    # Register two patients using the doctor account.
    login = client.post(
        "/api/auth/login",
        json={"username": "test_doctor", "password": "test_password"}
    )
    doctor_token = login.json()["access_token"]

    for name in ["Patient One", "Patient Two"]:
        response = client.post(
            "/api/patients/register",
            headers={"Authorization": f"Bearer {doctor_token}"},
            json={"name": name, "age": 30, "language": "en"}
        )
        assert response.status_code == 200

    # Delete all patients using reception.
    login = client.post(
        "/api/auth/login",
        json={"username": "test_reception", "password": "test_password"}
    )
    reception_token = login.json()["access_token"]

    response = client.delete(
        "/api/patients",
        headers={"Authorization": f"Bearer {reception_token}"}
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Deleted 2 patient(s)"

def test_doctor_cannot_delete_all_patients(client):
    # Register a patient.
    login = client.post(
        "/api/auth/login",
        json={"username": "test_doctor", "password": "test_password"}
    )
    token = login.json()["access_token"]

    registration = client.post(
        "/api/patients/register",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Protected Patient", "age": 30, "language": "en"}
    )

    assert registration.status_code == 200

    # Doctor attempts bulk deletion.
    response = client.delete(
        "/api/patients",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403

def test_reception_can_update_billing(client):
    login = client.post(
        "/api/auth/login",
        json={"username": "test_reception", "password": "test_password"}
    )
    token = login.json()["access_token"]

    registration = client.post(
        "/api/patients/register",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Billing Patient", "age": 30, "language": "en"}
    )
    patient_id = registration.json()["patient_id"]

    response = client.put(
        f"/api/patients/{patient_id}/billing",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "total_fee": 1500,
            "billing_status": "paid",
            "billing_notes": "Consultation and lab tests"
        }
    )

    assert response.status_code == 200


def test_doctor_cannot_update_billing(client):
    login = client.post(
        "/api/auth/login",
        json={"username": "test_doctor", "password": "test_password"}
    )
    token = login.json()["access_token"]

    response = client.put(
        "/api/patients/TEST-ID/billing",
        headers={"Authorization": f"Bearer {token}"},
        json={"total_fee": 1000, "billing_status": "paid"}
    )

    assert response.status_code == 403


def create_billing_patient(client):
    login = client.post(
        "/api/auth/login",
        json={"username": "test_reception", "password": "test_password"}
    )
    token = login.json()["access_token"]

    registration = client.post(
        "/api/patients/register",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Billing Test Patient", "age": 30, "language": "en"}
    )

    assert registration.status_code == 200

    return token, registration.json()["patient_id"]


def test_billing_rejects_invalid_status(client):
    token, patient_id = create_billing_patient(client)

    response = client.put(
        f"/api/patients/{patient_id}/billing",
        headers={"Authorization": f"Bearer {token}"},
        json={"billing_status": "completed"}
    )

    assert response.status_code == 400


def test_billing_rejects_negative_fee(client):
    token, patient_id = create_billing_patient(client)

    response = client.put(
        f"/api/patients/{patient_id}/billing",
        headers={"Authorization": f"Bearer {token}"},
        json={"total_fee": -500}
    )

    assert response.status_code == 422


def test_billing_rejects_invalid_fee_type(client):
    token, patient_id = create_billing_patient(client)

    response = client.put(
        f"/api/patients/{patient_id}/billing",
        headers={"Authorization": f"Bearer {token}"},
        json={"total_fee": "invalid"}
    )

    assert response.status_code == 422


def test_billing_rejects_excessive_notes(client):
    token, patient_id = create_billing_patient(client)

    response = client.put(
        f"/api/patients/{patient_id}/billing",
        headers={"Authorization": f"Bearer {token}"},
        json={"billing_notes": "A" * 2001}
    )

    assert response.status_code == 422

def test_billing_rejects_fractional_fee(client):
    token, patient_id = create_billing_patient(client)

    response = client.put(
        f"/api/patients/{patient_id}/billing",
        headers={"Authorization": f"Bearer {token}"},
        json={"total_fee": 150.50}
    )

    assert response.status_code == 422

def test_doctor_can_update_urgency(client):
    login = client.post(
        "/api/auth/login",
        json={"username": "test_doctor", "password": "test_password"}
    )
    token = login.json()["access_token"]

    registration = client.post(
        "/api/patients/register",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Urgency Test Patient", "age": 30, "language": "en"}
    )
    patient_id = registration.json()["patient_id"]

    response = client.put(
        f"/api/patients/{patient_id}/urgency",
        headers={"Authorization": f"Bearer {token}"},
        json={"urgency_level": "critical"}
    )

    assert response.status_code == 200


def test_reception_cannot_update_urgency(client):
    login = client.post(
        "/api/auth/login",
        json={"username": "test_reception", "password": "test_password"}
    )
    token = login.json()["access_token"]

    response = client.put(
        "/api/patients/TEST-ID/urgency",
        headers={"Authorization": f"Bearer {token}"},
        json={"urgency_level": "urgent"}
    )

    assert response.status_code == 403


def test_urgency_rejects_invalid_level(client):
    login = client.post(
        "/api/auth/login",
        json={"username": "test_doctor", "password": "test_password"}
    )
    token = login.json()["access_token"]

    registration = client.post(
        "/api/patients/register",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Urgency Validation Patient", "age": 30, "language": "en"}
    )
    patient_id = registration.json()["patient_id"]

    response = client.put(
        f"/api/patients/{patient_id}/urgency",
        headers={"Authorization": f"Bearer {token}"},
        json={"urgency_level": "emergency"}
    )

    assert response.status_code == 400

def create_lab_test_patient(client):
    doctor_login = client.post(
        "/api/auth/login",
        json={
            "username": "test_doctor",
            "password": "test_password"
        }
    )
    doctor_token = doctor_login.json()["access_token"]

    registration = client.post(
        "/api/patients/register",
        headers={"Authorization": f"Bearer {doctor_token}"},
        json={
            "name": "Lab Test Patient",
            "age": 30,
            "language": "en"
        }
    )

    assert registration.status_code == 200
    patient_id = registration.json()["patient_id"]

    record = client.post(
        f"/api/patients/{patient_id}/record",
        headers={"Authorization": f"Bearer {doctor_token}"},
        json={"lab_tests": ["Blood Sugar", "Hemoglobin"]}
    )

    assert record.status_code == 200

    lab_login = client.post(
        "/api/auth/login",
        json={
            "username": "test_lab",
            "password": "test_password"
        }
    )

    assert lab_login.status_code == 200
    lab_token = lab_login.json()["access_token"]

    return patient_id, lab_token

def test_lab_can_submit_valid_results(client):
    patient_id, lab_token = create_lab_test_patient(client)

    response = client.put(
        f"/api/patients/{patient_id}/lab",
        headers={"Authorization": f"Bearer {lab_token}"},
        json={
            "status": "results_ready",
            "results": {
                "Blood Sugar": "120 mg/dL",
                "Hemoglobin": "13.5 g/dL"
            }
        }
    )

    assert response.status_code == 200

def test_lab_rejects_missing_test_results(client):
    patient_id, lab_token = create_lab_test_patient(client)

    response = client.put(
        f"/api/patients/{patient_id}/lab",
        headers={"Authorization": f"Bearer {lab_token}"},
        json={
            "status": "results_ready",
            "results": {
                "Blood Sugar": "120 mg/dL"
            }
        }
    )

    assert response.status_code == 422

def test_lab_rejects_empty_result_values(client):
    patient_id, lab_token = create_lab_test_patient(client)

    response = client.put(
        f"/api/patients/{patient_id}/lab",
        headers={"Authorization": f"Bearer {lab_token}"},
        json={
            "status": "results_ready",
            "results": {
                "Blood Sugar": "",
                "Hemoglobin": "13.5 g/dL"
            }
        }
    )

    assert response.status_code == 422

def test_lab_rejects_non_object_results(client):
    patient_id, lab_token = create_lab_test_patient(client)

    response = client.put(
        f"/api/patients/{patient_id}/lab",
        headers={"Authorization": f"Bearer {lab_token}"},
        json={
            "status": "results_ready",
            "results": ["120 mg/dL", "13.5 g/dL"]
        }
    )

    assert response.status_code == 422

def test_doctor_cannot_update_lab_results(client):
    patient_id, _ = create_lab_test_patient(client)

    doctor_login = client.post(
        "/api/auth/login",
        json={
            "username": "test_doctor",
            "password": "test_password"
        }
    )
    doctor_token = doctor_login.json()["access_token"]

    response = client.put(
        f"/api/patients/{patient_id}/lab",
        headers={"Authorization": f"Bearer {doctor_token}"},
        json={
            "status": "results_ready",
            "results": {
                "Blood Sugar": "120 mg/dL",
                "Hemoglobin": "13.5 g/dL"
            }
        }
    )

    assert response.status_code == 403

def test_lab_rejects_invalid_status(client):
    patient_id, lab_token = create_lab_test_patient(client)

    response = client.put(
        f"/api/patients/{patient_id}/lab",
        headers={"Authorization": f"Bearer {lab_token}"},
        json={
            "status": "completed",
            "results": {
                "Blood Sugar": "120 mg/dL",
                "Hemoglobin": "13.5 g/dL"
            }
        }
    )

    assert response.status_code == 400