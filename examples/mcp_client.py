"""Minimal MCP SSE client for querying the CQP corpus server.

Usage:
    export CQP_MCP_TOKEN="your-bearer-token"
    python mcp_client.py list_corpora
    python mcp_client.py cqp_query '{"query": "[word=\\"very\\"]", "corpus": "CLMET"}'
"""
import os, requests, json, uuid, sys, threading, queue
import urllib3
urllib3.disable_warnings()

BASE = os.environ.get('CQP_MCP_BASE', 'https://corpus.zisu.edu.cn')
SSE_URL = f'{BASE}/mcp/sse'
TOKEN = f'Bearer {os.environ["CQP_MCP_TOKEN"]}'

def call_tool(tool_name, arguments=None):
    if arguments is None:
        arguments = {}

    events = queue.Queue()

    def sse_reader(resp):
        event_type = 'message'
        data_lines = []
        for line in resp.iter_lines(decode_unicode=True):
            if line is None:
                continue
            if line == '':
                # End of event
                if data_lines:
                    data = '\n'.join(data_lines)
                    events.put((event_type, data))
                event_type = 'message'
                data_lines = []
            elif line.startswith('event:'):
                event_type = line[6:].strip()
            elif line.startswith('data:'):
                data_lines.append(line[5:].strip())
            # Ignore comments (: ping) and other lines

    # Connect SSE
    resp = requests.get(SSE_URL, headers={'Authorization': TOKEN},
                        stream=True, timeout=120, verify=False)
    t = threading.Thread(target=sse_reader, args=(resp,), daemon=True)
    t.start()

    # Wait for endpoint
    msg_endpoint = None
    while True:
        etype, edata = events.get(timeout=30)
        if etype == 'endpoint':
            msg_endpoint = BASE + edata
            break

    post_h = {'Authorization': TOKEN, 'Content-Type': 'application/json'}

    # Initialize
    init_id = str(uuid.uuid4())[:8]
    requests.post(msg_endpoint, json={
        "jsonrpc": "2.0", "id": init_id, "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "mcp-client", "version": "0.1.0"}
        }
    }, headers=post_h, verify=False, timeout=10)

    while True:
        etype, edata = events.get(timeout=30)
        if etype == 'message':
            data = json.loads(edata)
            if data.get("id") == init_id:
                break

    # Initialized
    requests.post(msg_endpoint, json={
        "jsonrpc": "2.0", "method": "notifications/initialized"
    }, headers=post_h, verify=False, timeout=10)

    # Call tool
    call_id = str(uuid.uuid4())[:8]
    requests.post(msg_endpoint, json={
        "jsonrpc": "2.0", "id": call_id, "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments}
    }, headers=post_h, verify=False, timeout=60)

    while True:
        etype, edata = events.get(timeout=120)
        if etype == 'message':
            data = json.loads(edata)
            if data.get("id") == call_id:
                return data

if __name__ == "__main__":
    tool = sys.argv[1] if len(sys.argv) > 1 else "list_corpora"
    args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    result = call_tool(tool, args)
    if result and "result" in result:
        content = result["result"].get("content", [])
        for item in content:
            if item.get("type") == "text":
                print(item["text"])
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))
