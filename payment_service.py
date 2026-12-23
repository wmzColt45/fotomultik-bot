import os
import uuid
import requests

def create_yookassa_payment(amount_rub, description, return_url="https://t.me"):
    shop_id = os.getenv("YOOKASSA_SHOP_ID")
    secret_key = os.getenv("YOOKASSA_SECRET_KEY")
    if not shop_id or not secret_key:
        raise ValueError("Ключи YOOKASSA_SHOP_ID или YOOKASSA_SECRET_KEY не найдены на сервере.")

    payload = {
        "amount": {"value": f"{amount_rub:.2f}", "currency": "RUB"},
        "capture": True,
        "confirmation": {"type": "redirect", "return_url": return_url},
        "description": description,
        "receipt": {
            "customer": {"email": "client@fotomultik.ru"},
            "items": [{
                "description": description[:128],
                "quantity": "1.00",
                "amount": {"value": f"{amount_rub:.2f}", "currency": "RUB"},
                "vat_code": 1
            }]
        }
    }
    res = requests.post(
        "https://yookassa.ru",
        json=payload,
        auth=(shop_id, secret_key),
        headers={"Idempotence-Key": str(uuid.uuid4())},
        timeout=20
    )
    data = res.json()
    if res.status_code not in (200, 201):
        raise RuntimeError(f"Ошибка ЮKassa: {data.get('description', res.text)}")
    return data["id"], data["confirmation"]["confirmation_url"]

def check_yookassa_payment(payment_id):
    shop_id = os.getenv("YOOKASSA_SHOP_ID")
    secret_key = os.getenv("YOOKASSA_SECRET_KEY")
    res = requests.get(
        f"https://yookassa.ru{payment_id}",
        auth=(shop_id, secret_key),
        timeout=20
    )
    return res.json().get("status") == "succeeded"
