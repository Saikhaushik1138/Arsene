import httpx


class Client:
    def __init__(self, port, token):
        self.url = f"http://127.0.0.1:{port}"
        self.headers = {"Authorization": "Bearer " + token}

    def request(self, method, path, payload=None, timeout=600):
        try:
            with httpx.Client(
                base_url=self.url, headers=self.headers, trust_env=False, timeout=timeout
            ) as client:
                response = client.request(method, path, json=payload)
            data = response.json()
            if response.is_error:
                raise ValueError(data["error"]["message"])
            return data
        except httpx.HTTPError as exc:
            raise ValueError("The local backend is unavailable or timed out.") from exc
