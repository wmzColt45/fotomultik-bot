import os
import uuid
import requests

def create_yookassa_payment(amount_rub, description, user_id):
    shop_id = (os.getenv("YOOKASSA_SHOP_ID") or "").strip()
    secret_key = (os.getenv("YOOKASSA_SECRET_KEY") or "").strip()
    if not shop_id or not secret_key:
        print("ОШИБКА: не найдены YOOKASSA_SHOP_ID или YOOKASSA_SECRET_KEY", flush=True)
        return None, None

    api_url = "https://" + "api.yookassa.ru/v3/payments"
    headers = {"Idempotence-Key": str(uuid.uuid4()), "Content-Type": "application/json"}
    payload = {
        "amount": {"value": f"{amount_rub:.2f}", "currency": "RUB"},
        "confirmation": {"type": "redirect", "return_url": "https://t.me"},
        "capture": True,
        "description": description,
        "metadata": {"user_id": str(user_id)},
        "receipt": {
            "customer": {"email": "client@fotomultik.ru"},
            "items": [{
                "description": description[:128],
                "quantity": "1.00",
                "amount": {"value": f"{amount_rub:.2f}", "currency": "RUB"},
                "vat_code": 1,
                "payment_mode": "full_payment",
                "payment_subject": "service"
            }]
        }
    }
    resp = requests.post(api_url, json=payload, auth=(shop_id, secret_key), headers=headers, timeout=20)
    if resp.status_code in (200, 201):
        data = resp.json()
        return data["id"], data["confirmation"]["confirmation_url"]
    print(f"ОШИБКА ЮKassa ({resp.status_code}): {resp.text}", flush=True)
    return None, None

def check_yookassa_payment(payment_id):
    shop_id = (os.getenv("YOOKASSA_SHOP_ID") or "").strip()
    secret_key = (os.getenv("YOOKASSA_SECRET_KEY") or "").strip()
    if not shop_id or not secret_key or not payment_id:
        return False
    api_url = "https://" + f"api.yookassa.ru/v3/payments/{payment_id}"
    resp = requests.get(api_url, auth=(shop_id, secret_key), timeout=15)
    if resp.status_code == 200:
        return resp.json().get("status") == "succeeded"
    return False
