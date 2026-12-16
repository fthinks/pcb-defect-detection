import base64
import os
import json
import webbrowser
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pcb import *

os.chdir(ROOT)
samples = manifest("test")
rf = cv.ml.RTrees_load("results/multi.xml")


def png(im):
    return "data:image/png;base64," + base64.b64encode(cv.imencode(".png",im)[1]).decode()


class Handler(BaseHTTPRequestHandler):
    def reply(self, data, mime="application/json", status=200):
        if not isinstance(data,bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self.reply(Path("viewer.html").read_bytes(),"text/html")
        elif self.path == "/samples":
            self.reply([list(samples),NAMES])
        elif self.path == "/icons.js":
            self.reply(Path("icons.js").read_bytes(),"text/javascript")
        else:
            self.send_error(404)

    def do_POST(self):
        try:
            size = int(self.headers["Content-Length"])
            if self.path!="/detect" or not 0<size<=8000000:
                raise ValueError
            req = json.loads(self.rfile.read(size))
            if "files" in req:
                a,b = [cv.imdecode(np.frombuffer(base64.b64decode(x.split(",")[1]),np.uint8),0) for x in req["files"]]
            else:
                a,b = images(samples[req["key"]])
            if a.shape!=b.shape or b.shape!=(640,640):
                raise ValueError
            pred,shift,reg,score,mask=detect(a,b,rf,req["align"])
            self.reply(dict(boxes=pred,shift=shift,images=list(map(png,(reg,b,score,mask)))))
        except (ValueError,KeyError,IndexError,AttributeError,cv.error,TypeError):
            self.reply({"error":"请选择两张640×640的模板图与待检图。"},status=400)


if __name__=="__main__":
    # A browser may open idle connections before requesting the page.
    with ThreadingHTTPServer(("127.0.0.1",8793),Handler) as httpd:
        print("PCB ready: http://127.0.0.1:8793/", flush=True)
        if "--open" in sys.argv:
            webbrowser.open("http://127.0.0.1:8793")
        httpd.serve_forever()
