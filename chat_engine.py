import json
import threading
import queue
import requests

class ChatEngine:
    def __init__(self, api_url="http://localhost:11434", api_key="", model_name="smollm2:135m"):
        self.api_url = api_url.strip()
        self.api_key = api_key.strip()
        self.model_name = model_name.strip()
        self.history = []  # List of dicts: {"role": "user"/"assistant", "content": "..."}
        self.system_prompt = "You are a helpful, friendly AI assistant. Answer clearly in Hebrew."

    def update_settings(self, api_url, api_key, model_name):
        self.api_url = api_url.strip()
        self.api_key = api_key.strip()
        self.model_name = model_name.strip()

    def get_headers(self):
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def get_full_url(self):
        # Determine endpoint path based on base url
        url = self.api_url
        if "/api/chat" in url or "/v1/chat/completions" in url:
            return url
        
        # If it's a base URL, decide based on typical structure
        if "/v1" in url:
            return f"{url.rstrip('/')}/chat/completions"
        else:
            return f"{url.rstrip('/')}/api/chat"

    def fetch_available_models(self):
        """Fetch models from the server. Tries Ollama /api/tags first, then OpenAI /v1/models."""
        headers = self.get_headers()
        base_url = self.api_url.rstrip('/')
        
        # Try Ollama /api/tags
        try:
            url = f"{base_url}/api/tags"
            response = requests.get(url, headers=headers, timeout=3)
            if response.status_code == 200:
                data = response.json()
                if "models" in data:
                    return [m["name"] for m in data["models"]]
        except Exception:
            pass

        # Try OpenAI-compatible /v1/models
        try:
            # Check if /v1 is already in base_url, otherwise append it
            v1_url = base_url if "/v1" in base_url else f"{base_url}/v1"
            url = f"{v1_url}/models"
            response = requests.get(url, headers=headers, timeout=3)
            if response.status_code == 200:
                data = response.json()
                if "data" in data:
                    return [m["id"] for m in data["data"]]
        except Exception:
            pass

        # Fallback default list if connection fails
        return ["smollm2:135m", "llama3.2", "gemma2:2b", "mistral", "phi3"]

    def test_connection(self):
        """Test connection to the API URL. Returns (success, message)."""
        headers = self.get_headers()
        base_url = self.api_url.rstrip('/')
        try:
            # Try a lightweight GET to verify URL
            # If Ollama, GET base URL returns "Ollama is running"
            response = requests.get(base_url, headers=headers, timeout=3)
            if response.status_code == 200:
                return True, "Connected successfully!"
            return True, f"Connected with status code {response.status_code}"
        except requests.exceptions.ConnectionError:
            return False, f"Could not connect to {base_url}. Is the local server running?"
        except Exception as e:
            return False, f"Connection failed: {str(e)}"

    def send_message_stream(self, prompt, event_queue):
        """
        Starts a background thread to send the message and streams responses into the event_queue.
        The queue will receive tuples:
        - ('chunk', text_chunk)
        - ('done', full_response_text)
        - ('error', error_message)
        """
        self.history.append({"role": "user", "content": prompt})
        
        # Prepare messages including system prompt and history
        messages = []
        if self.system_prompt:
            messages.append({"role": "system", "content": self.system_prompt})
        messages.extend(self.history)

        url = self.get_full_url()
        headers = self.get_headers()

        # Decide request format
        is_openai = "/v1/" in url
        
        if is_openai:
            payload = {
                "model": self.model_name,
                "messages": messages,
                "stream": True
            }
        else:
            payload = {
                "model": self.model_name,
                "messages": messages,
                "stream": True
            }

        def worker():
            try:
                response = requests.post(url, json=payload, headers=headers, stream=True, timeout=15)
                if response.status_code != 200:
                    error_msg = f"HTTP Error {response.status_code}: {response.text}"
                    event_queue.put(("error", error_msg))
                    # Remove last user message from history on failure
                    if self.history:
                        self.history.pop()
                    return

                full_response = ""
                
                for line in response.iter_lines():
                    if not line:
                        continue
                    
                    decoded_line = line.decode("utf-8").strip()
                    
                    # Parse OpenAI SSE stream
                    if is_openai:
                        if decoded_line.startswith("data: "):
                            data_str = decoded_line[6:]
                            if data_str == "[DONE]":
                                break
                            try:
                                chunk_json = json.loads(data_str)
                                choices = chunk_json.get("choices", [])
                                if choices:
                                    delta = choices[0].get("delta", {})
                                    chunk = delta.get("content", "")
                                    if chunk:
                                        full_response += chunk
                                        event_queue.put(("chunk", chunk))
                            except Exception:
                                pass
                    # Parse native Ollama stream
                    else:
                        try:
                            chunk_json = json.loads(decoded_line)
                            message = chunk_json.get("message", {})
                            chunk = message.get("content", "")
                            if chunk:
                                full_response += chunk
                                event_queue.put(("chunk", chunk))
                            if chunk_json.get("done", False):
                                break
                        except Exception:
                            pass
                
                # Append assistant reply to history
                self.history.append({"role": "assistant", "content": full_response})
                event_queue.put(("done", full_response))

            except Exception as e:
                event_queue.put(("error", f"Error communicating with model: {str(e)}"))
                if self.history and self.history[-1]["role"] == "user":
                    self.history.pop()

        threading.Thread(target=worker, daemon=True).start()

    def clear_history(self):
        self.history = []
