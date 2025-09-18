from flask import Flask, request, jsonify, make_response
from flask_cors import CORS
import json, os

app = Flask(__name__)
CORS(app)

DATA_FILE = "data.json"
USERS_FILE = "users.json"

# --- HTML Frontend ---
INDEX_HTML = """
<!DOCTYPE html>
<html>
<head>
  <title>TimesScheduler</title>
  <style>
    body { font-family: Arial, sans-serif; margin: 20px; }
    h1 { color: #2c3e50; }
    input, button, select { padding: 8px; margin: 5px; }
    pre { background: #f4f4f4; padding: 10px; }
  </style>
</head>
<body>
  <h1>📅 TimesScheduler</h1>
  <h2>Generate Timetable</h2>
  <label>Department:</label>
  <input id="dept"><br>
  <label>Shift:</label>
  <select id="shift"><option>Morning</option><option>Evening</option></select><br>
  <button onclick="generate()">Generate</button>
  <pre id="output"></pre>
  <h2>Approval Workflow</h2>
  <button onclick="loadPending()">Load Pending</button>
  <div id="pending"></div>

  <script>
    async function generate() {
      let res = await fetch('/api/generate', {
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({
          department: document.getElementById('dept').value,
          shift: document.getElementById('shift').value,
          courses:[{name:"Math", teacher:"T1", duration:2}],
          rooms:[{name:"R1"}],
          timeslots:[{id:"Mon-9am"},{id:"Mon-10am"}],
          options:{avoidTeacherOverlap:true}
        })
      });
      let data = await res.json();
      document.getElementById('output').innerText = JSON.stringify(data, null, 2);
    }

    async function loadPending() {
      let res = await fetch('/api/pending');
      let data = await res.json();
      let div = document.getElementById('pending');
      div.innerHTML = "";
      data.forEach((t,i)=>{
        let block = document.createElement('div');
        block.innerHTML = "<pre>"+JSON.stringify(t,null,2)+"</pre>" +
          "<button onclick='approve("+i+")'>Approve</button>" +
          "<button onclick='reject("+i+")'>Reject</button>";
        div.appendChild(block);
      });
    }

    async function approve(i){
      await fetch('/api/approve/'+i,{method:'POST'});
      loadPending();
    }

    async function reject(i){
      await fetch('/api/reject/'+i,{method:'POST'});
      loadPending();
    }
  </script>
</body>
</html>
"""

def save_json(fname, d):
    with open(fname, "w") as f: json.dump(d, f, indent=2)

def load_json(fname):
    if not os.path.exists(fname): return {}
    with open(fname) as f: return json.load(f)

# Default user
if not os.path.exists(USERS_FILE):
    save_json(USERS_FILE, {"admin":"admin123"})

@app.route("/")
def index():
    return make_response(INDEX_HTML)

@app.route("/api/generate", methods=["POST"])
def generate():
    payload = request.get_json()
    dept, shift = payload.get("department"), payload.get("shift")
    courses, rooms, timeslots = payload.get("courses",[]), payload.get("rooms",[]), payload.get("timeslots",[])
    assignments, tbusy, rbusy, idx = [], {}, {}, 0
    for c in courses:
        dur, placed = int(c.get("duration",1)), 0
        while placed < dur and idx < len(timeslots):
            ts = timeslots[idx]; teacher=c.get("teacher")
            conflict = teacher in tbusy and ts["id"] in tbusy[teacher]
            room=None
            for r in rooms:
                if r["name"] in rbusy and ts["id"] in rbusy[r["name"]]: continue
                room=r["name"]; break
            if not conflict and room:
                assignments.append({"dept":dept,"shift":shift,"timeslot":ts,"course":c["name"],"teacher":teacher,"room":room})
                tbusy.setdefault(teacher,set()).add(ts["id"])
                rbusy.setdefault(room,set()).add(ts["id"])
                placed+=1
            idx+=1
    data = load_json(DATA_FILE) or {"pending":[],"approved":[]}
    data["pending"].append(assignments)
    save_json(DATA_FILE,data)
    return jsonify({"status":"Pending approval","assignments":assignments})

@app.route("/api/pending")
def pending():
    data=load_json(DATA_FILE)
    return jsonify(data.get("pending",[]))

@app.route("/api/approve/<int:i>", methods=["POST"])
def approve(i):
    data=load_json(DATA_FILE)
    if 0<=i<len(data.get("pending",[])):
        timetable=data["pending"].pop(i)
        data.setdefault("approved",[]).append(timetable)
        save_json(DATA_FILE,data)
    return jsonify({"message":"Approved"})

@app.route("/api/reject/<int:i>", methods=["POST"])
def reject(i):
    data=load_json(DATA_FILE)
    if 0<=i<len(data.get("pending",[])):
        data["pending"].pop(i)
        save_json(DATA_FILE,data)
    return jsonify({"message":"Rejected"})

if __name__=="__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
