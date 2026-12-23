import os
import uuid
import requests

YOOKASSA_API = "https://yookassa.ru"

def create_yookassa_payment(amount_rub, description, user_id, bot_username="FotoMultik_bot"):
    shop_id = os.getenv("YOOKASSA_SHOP_ID", "").strip()
    secret_key = os.getenv("YOOKASSA_SECRET_KEY", "").strip()
    if not shop_id or not secret_key:
        raise ValueError("Не настроены YOOKASSA_SHOP_ID или YOOKASSA_SECRET_KEY на сервере.")

    payload = {
        "amount": {
            "value": f"{amount_rub:.2f}",
            "currency": "RUB"
        },
        "capture": True,
        "confirmation": {
            "type": "redirect",
            "return_url": f"https://t.me{bot_username}"
        },
        "description": description[:128],
        "metadata": {
            "telegram_user_id": str(user_id)
        },
        "receipt": {
            "customer": {
                "email": "client@fotomultik.ru"
            },
            "items": [
                {
                    "description": description[:128],
                    "quantity": "1.00",
                    "amount": {
                        "value": f"{amount_rub:.2f}",
                        "currency": "RUB"
                    },
                    "vat_code": 1,
                    "payment_mode": "full_payment",
                    "payment_subject": "service"
                }
            ]
        }
    }

    resp = requests.post(
        YOOKASSA_API,
        json=payload,
        auth=(shop_id, secret_key),
        headers={"Idempotence-Key": str(uuid.uuid4())},
        timeout=20
    )
    data = resp.json()
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Ошибка ЮKassa: {data.get('description', resp.text)}")

    return data["id"], data["confirmation"]["confirmation_url"]

def check_yookassa_payment(payment_id):
    shop_id = os.getenv("YOOKASSA_SHOP_ID", "").strip()
    secret_key = os.getenv("YOOKASSA_SECRET_KEY", "").strip()
    resp = requests.get(
        f"{YOOKASSA_API}/{payment_id}",
        auth=(shop_id, secret_key),
        timeout=20
    )
    if resp.status_code != 200:
        return "pending"
    return resp.json().get("status", "pending")
