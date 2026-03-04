import json
import time

from worker.config import settings
from worker.processor import process_import_job, sqs_client


def run_worker() -> None:
    if not settings.sqs_queue_url:
        print("SQS_QUEUE_URL não configurada. Worker aguardando configuração.")
        return

    sqs = sqs_client()
    while True:
        response = sqs.receive_message(
            QueueUrl=settings.sqs_queue_url,
            MaxNumberOfMessages=10,
            WaitTimeSeconds=10,
        )
        messages = response.get("Messages", [])
        for message in messages:
            body = json.loads(message["Body"])
            try:
                process_import_job(body)
                sqs.delete_message(QueueUrl=settings.sqs_queue_url, ReceiptHandle=message["ReceiptHandle"])
            except Exception as exc:  # noqa: BLE001
                print(f"Falha no processamento da mensagem: {exc}")
        time.sleep(settings.worker_poll_seconds)


if __name__ == "__main__":
    run_worker()
