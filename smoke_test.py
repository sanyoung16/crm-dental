import threading
import time
import urllib.request
import json
import uvicorn
import main

PORT = 8123

def run_server():
    uvicorn.run(main.app, host="127.0.0.1", port=PORT, log_level="error")

t = threading.Thread(target=run_server, daemon=True)
t.start()
time.sleep(2.5)

def req(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=data, method=method)
    r.add_header("Content-Type", "application/json")
    try:
        resp = urllib.request.urlopen(r)
        return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())

# 1. Create
s, j = req("POST", "/api/requests", {"client_name": "Иван", "phone_number": "+7-999-111-22-33", "request_text": "Болит зуб, нужен осмотр"})
print("CREATE", s, "| id =", j["requests"][-1]["id"])
rid = j["requests"][-1]["id"]

# 2. List
s, j = req("GET", "/api/requests")
print("LIST", s, "| count =", len(j["requests"]))

# 3. Update status
s, j = req("PUT", f"/api/requests/{rid}", {"status": "In Progress"})
print("PUT_STATUS", s, "|", j["requests"][-1]["status"])

# 4. Invalid status rejected
s, j = req("PUT", f"/api/requests/{rid}", {"status": "Bad"})
print("PUT_BAD", s)

# 5. Create with invalid status rejected
s, j = req("POST", "/api/requests", {"client_name": "Тест", "phone_number": "1", "request_text": "x", "status": "Bad"})
print("POST_BAD", s)

# 6. Empty name rejected
s, j = req("POST", "/api/requests", {"client_name": "   ", "phone_number": "1", "request_text": "x"})
print("POST_EMPTY", s)

# 7. Delete
s, j = req("DELETE", f"/api/requests/{rid}")
print("DELETE", s, "| remaining =", len(j["requests"]))

# 8. Hello
s, j = req("GET", "/api/hello")
print("HELLO", s, "|", j["message"])

print("SMOKE_OK")

