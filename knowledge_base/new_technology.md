# QuantumForge Digital Twin — Real-Time Sensor Integration

## Overview
The QuantumForge Digital Twin platform now supports real-time sensor data integration via MQTT and OPC UA protocols. This feature enables live synchronization between physical industrial assets and their digital counterparts.

## Configuration
```yaml
sensor_integration:
  protocol: MQTT
  broker: mqtt.digitaltwin.quantumforge.io:1883
  topics:
    - factory/+/temperature
    - factory/+/vibration
    - factory/+/pressure
  update_frequency: 100ms
```

## Supported Protocols
- **MQTT** — lightweight pub/sub for IoT sensor networks
- **OPC UA** — industrial automation standard
- **Modbus TCP** — legacy SCADA systems

## Known Limitations
- Maximum 10,000 concurrent sensor streams per Digital Twin instance
- OPC UA discovery takes up to 30 seconds for large plant networks
- Modbus TCP requires firmware version 2.4+ on the gateway device

## Onboarding Checklist
1. Register sensor gateway in QuantumForge Core Admin
2. Configure MQTT broker endpoint (contact DevOps for TLS cert)
3. Map sensor tags to Digital Twin parameters in the Modeling UI
4. Run sensor validation test via `/api/v1/sensors/validate`
5. Monitor ingestion metrics in Grafana dashboard `DT-Sensor-Health`
