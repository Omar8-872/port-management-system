# 5. UML diagrams

All pictures are in `docs/diagrams/`. The new ones are drawn by `python3 tools/make_diagrams.py`
(needs Graphviz `dot` and matplotlib), so they can be regenerated after a design change. The earlier
PlantUML / Mermaid sources (`ships_containers` class, storage activity, customs sequence) are kept in `/diagrams`.

## 5.1 Use case diagram
Two actors: the **Officer** (read-only in port modules; can inspect, invoice and export in customs) and the **Manager**, who is an Officer with extra rights (change data, deliver, administer).

![Use case diagram](diagrams/use_case_diagram.png)

## 5.2 Class diagram (whole system)
Domain model (Ship, Container, enums), services, the repository interface with in-memory and SQLite implementations, storage, customs, delivery, reports and the session.

![Class diagram](diagrams/class_diagram_system.png)

Class diagram for ships and containers only: `diagrams/class_diagram_ships_containers.puml`.

## 5.3 Activity diagrams
**Customs inspection** - from selecting a container to the invoice:

![Customs activity](diagrams/activity_customs_inspection.png)

**Delivery / truck exit:**

![Delivery activity](diagrams/activity_delivery_exit.png)

Storage allocation activity: `diagrams/activity_diagram_storage_management.puml`.

## 5.4 Sequence diagrams
**Sign in:**

![Login sequence](diagrams/sequence_login.png)

**Allocate a container to a warehouse:**

![Allocate sequence](diagrams/sequence_allocate_storage.png)

**Complete a delivery:**

![Delivery sequence](diagrams/sequence_delivery.png)

Customs sequence: `diagrams/customs_sequence.png`.

## 5.5 Container life cycle (state diagram)
Allowed status changes enforced by `ALLOWED_TRANSITIONS` in `modules/ships_containers/service.py`.

![Container states](diagrams/state_container_lifecycle.png)
