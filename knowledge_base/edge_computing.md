# Edge Computing Module for Digital Twin

## Overview
The Edge Computing Module extends QuantumForge Digital Twin to run inference directly on factory floor gateways. This reduces latency and bandwidth requirements for real-time applications.

## Requirements
- Hardware: NVIDIA Jetson Orin or equivalent
- OS: Ubuntu 22.04 LTS
- Docker Runtime: nvidia-container-toolkit

## Deployment
```bash
docker pull quantumforge/edge-agent:latest
docker run -d \
  --name qf-edge-agent \
  --runtime nvidia \
  -e CORE_API=https://api.digitaltwin.quantumforge.io \
  -v /var/run/docker.sock:/var/run/docker.sock \
  quantumforge/edge-agent:latest
```

## Performance Metrics
- Model inference: < 50ms per prediction
- Sensor aggregation: 10,000 readings/sec
- Local cache: 1GB rotating buffer
- Sync interval to cloud: every 60 seconds

## Troubleshooting
If the edge agent fails to connect to the core API, verify:
1. Network access to `api.digitaltwin.quantumforge.io:443`
2. TLS certificate validity (check `/etc/ssl/certs/`)
3. API key in environment variable `CORE_API_KEY`
