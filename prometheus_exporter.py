from flask import Flask, request, jsonify, Response
import os
import time
import requests
import psutil

from prometheus_client import (
    Counter, Histogram, Gauge,
    generate_latest, CONTENT_TYPE_LATEST
)

app = Flask(__name__)

#  Config 
MODEL_URL = os.getenv("MODEL_URL", "http://localhost:8000/invocations")

#  Prometheus Metrics 
inference_requests_total = Counter(
    "inference_requests_total", "Total inference requests"
)
inference_success_total = Counter(
    "inference_success_total", "Total successful inference requests"
)
inference_failed_total = Counter(
    "inference_failed_total", "Total failed inference requests"
)

inference_latency_seconds = Histogram(
    "inference_latency_seconds", "Inference latency in seconds"
)

inference_inprogress = Gauge(
    "inference_inprogress", "Number of in-progress inference requests"
)

system_cpu_usage_percent = Gauge(
    "system_cpu_usage_percent", "System CPU usage percent"
)
system_memory_usage_percent = Gauge(
    "system_memory_usage_percent", "System memory usage percent"
)

#  Routes 
@app.route("/metrics", methods=["GET"])
def metrics():
    # update system metrics setiap kali di-scrape
    system_cpu_usage_percent.set(psutil.cpu_percent(interval=0.2))
    system_memory_usage_percent.set(psutil.virtual_memory().percent)
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)

@app.route("/predict", methods=["POST"])
def predict():
    inference_requests_total.inc()
    inference_inprogress.inc()
    start = time.time()

    try:
        payload = request.get_json(force=True)

        # Proxy request ke MLflow model server
        resp = requests.post(MODEL_URL, json=payload, timeout=10)

        latency = time.time() - start
        inference_latency_seconds.observe(latency)

        if 200 <= resp.status_code < 300:
            inference_success_total.inc()
            return jsonify(resp.json()), resp.status_code
        else:
            inference_failed_total.inc()
            # kembalikan error dari model apa adanya (biar kelihatan kalau format salah)
            return jsonify({
                "error": "Model server returned non-2xx",
                "status_code": resp.status_code,
                "text": resp.text
            }), 500

    except Exception as e:
        inference_failed_total.inc()
        latency = time.time() - start
        inference_latency_seconds.observe(latency)
        return jsonify({"error": str(e)}), 500

    finally:
        inference_inprogress.dec()

if __name__ == "__main__":
    print(f"Exporter running on http://localhost:8001 | proxy to MODEL_URL={MODEL_URL}")
    app.run(host="0.0.0.0", port=8001)
