Here's my **Software Architecture** blueprint for **Check Battery Laptop**:

**Component Flow**
```text
[Web/Mobile UI] -> [API Gateway / Auth] -> [CheckBatteryLaptop Service]
                                               |-> [PostgreSQL Primary]
                                               |-> [Redis Cache]
                                               |-> [Event Bus / Workers]
```

**Service Boundaries**
- **API Gateway:** TLS termination, JWT auth, rate limiting, request IDs.
- **CheckBatteryLaptop Domain Service:** Pure business rules isolated from DB/HTTP frameworks.
- **Async Worker:** Handles notifications, exports, and slow side effects via queue.

**Key ADR Trade-offs**
- Start as a **modular monolith** if team size is small; split out `check_battery_laptop` service when traffic or deploy cadence diverges.
- Favor **strong consistency** for core writes (PostgreSQL ACID) and **eventual consistency** for feeds/analytics (events + cache).

**Next Team Handoff:** Want me to pass **Check Battery Laptop** to **Omar (Backend Engineer)** next?
