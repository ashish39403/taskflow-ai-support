import base64

from backend.app.gmail.sync import parse_gmail_message, sync_full_mailbox, sync_history


def _encoded(value: str) -> str:
    return base64.urlsafe_b64encode(value.encode()).decode().rstrip("=")


def test_parse_gmail_full_message_extracts_body_headers_and_attachment() -> None:
    message = parse_gmail_message(
        {
            "id": "msg-1",
            "threadId": "thread-1",
            "internalDate": "1700000000000",
            "labelIds": ["INBOX"],
            "payload": {
                "headers": [
                    {"name": "From", "value": "Customer <CUSTOMER@example.com>"},
                    {"name": "Subject", "value": "Help"},
                ],
                "parts": [
                    {"mimeType": "text/plain", "body": {"data": _encoded("Hello")}},
                    {"mimeType": "application/pdf", "filename": "log.pdf", "body": {}},
                ],
            },
        }
    )

    assert message.message_id == "msg-1"
    assert message.sender_address == "customer@example.com"
    assert message.body == "Hello"
    assert message.has_attachments is True


def test_sync_history_deduplicates_added_message_ids() -> None:
    class FakeRequest:
        def execute(self) -> dict[str, object]:
            return {
                "historyId": "h-2",
                "history": [
                    {"messagesAdded": [{"message": {"id": "msg-1"}}]},
                    {"messagesAdded": [{"message": {"id": "msg-1"}}]},
                ],
            }

    class FakeMessages:
        def get(self, **_: object) -> FakeRequest:
            class MessageRequest:
                def execute(self) -> dict[str, object]:
                    return {
                        "id": "msg-1",
                        "threadId": "thread-1",
                        "payload": {
                            "headers": [
                                {"name": "From", "value": "customer@example.com"}
                            ],
                            "body": {"data": _encoded("Hello")},
                        },
                    }

            return MessageRequest()

    class FakeHistory:
        def list(self, **_: object) -> FakeRequest:
            return FakeRequest()

    class FakeUsers:
        def history(self) -> FakeHistory:
            return FakeHistory()

        def messages(self) -> FakeMessages:
            return FakeMessages()

    class FakeService:
        def __init__(self) -> None:
            self.user_api = FakeUsers()

        def users(self) -> FakeUsers:
            return self.user_api

    page = sync_history(FakeService(), "h-1")

    assert page.next_history_id == "h-2"
    assert [message.message_id for message in page.messages] == ["msg-1"]


def test_sync_full_mailbox_pages_ids_and_uses_profile_cursor() -> None:
    class FakeRequest:
        def __init__(self, response: dict[str, object]) -> None:
            self.response = response

        def execute(self) -> dict[str, object]:
            return self.response

    class FakeMessages:
        def __init__(self) -> None:
            self.page_calls = 0

        def list(self, **kwargs: object) -> FakeRequest:
            self.page_calls += 1
            if self.page_calls == 1:
                assert kwargs["pageToken"] is None
                return FakeRequest(
                    {
                        "messages": [{"id": "msg-1"}],
                        "nextPageToken": "next",
                    }
                )
            assert kwargs["pageToken"] == "next"
            return FakeRequest({"messages": [{"id": "msg-1"}, {"id": "msg-2"}]})

        def get(self, **kwargs: object) -> FakeRequest:
            message_id = kwargs["id"]
            return FakeRequest(
                {
                    "id": message_id,
                    "threadId": f"thread-{message_id}",
                    "payload": {
                        "headers": [
                            {"name": "From", "value": "customer@example.com"}
                        ],
                        "body": {"data": _encoded("Hello")},
                    },
                }
            )

    class FakeHistory:
        def __init__(self, messages: FakeMessages) -> None:
            self.messages = messages

        def list(self, **_: object) -> FakeRequest:
            raise AssertionError("full sync must not use history.list")

    class FakeUsers:
        def __init__(self) -> None:
            self.message_api = FakeMessages()

        def messages(self) -> FakeMessages:
            return self.message_api

        def history(self) -> FakeHistory:
            return FakeHistory(self.message_api)

        def getProfile(self, **_: object) -> FakeRequest:
            return FakeRequest({"historyId": "h-current"})

    class FakeService:
        def __init__(self) -> None:
            self.user_api = FakeUsers()

        def users(self) -> FakeUsers:
            return self.user_api

    page = sync_full_mailbox(FakeService())

    assert page.next_history_id == "h-current"
    assert [message.message_id for message in page.messages] == ["msg-1", "msg-2"]
