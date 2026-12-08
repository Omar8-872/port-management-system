"""Render the UML diagrams in docs/diagrams (needs: graphviz `dot`, matplotlib).

    python3 tools/make_diagrams.py
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "docs" / "diagrams"
OUT.mkdir(parents=True, exist_ok=True)


def dot(name: str, source: str) -> None:
    src = OUT / f"{name}.dot"
    src.write_text(source, encoding="utf-8")
    subprocess.run(["dot", "-Tpng", "-Gdpi=130", str(src), "-o", str(OUT / f"{name}.png")], check=True)
    src.unlink()


# --------------------------------------------------------------------------- #
# 1. Use case diagram
# --------------------------------------------------------------------------- #
def use_case() -> None:
    officer = [
        ("Log in / Log out", "auth"), ("Change own password", "auth"),
        ("View dashboard", "rep"), ("Search and filter records", "rep"),
        ("View monthly report", "rep"), ("Export tables / reports (CSV)", "rep"),
        ("View ships, containers, storage", "ship"),
        ("Inspect container (clear / hold / reject)", "cus"),
        ("Issue invoice / save PDF", "cus"),
    ]
    manager = [
        ("Add / edit / delete ships", "ship"), ("Add / edit / delete containers", "ship"),
        ("Assign / unassign / transfer containers", "ship"),
        ("Allocate / move / release storage", "sto"),
        ("Create delivery note and complete exit", "del"),
        ("Link customs and port container", "cus"), ("Change fees and limits", "cus"),
        ("Manage users and permissions", "adm"), ("Backup and restore", "adm"),
        ("Read audit log", "adm"),
    ]
    colors = {"auth": "#E8EAF6", "rep": "#E0F2F1", "ship": "#E3F2FD", "sto": "#FFF3E0",
              "cus": "#FCE4EC", "del": "#F1F8E9", "adm": "#EDE7F6"}
    lines = ["digraph G {", "rankdir=LR; splines=true; nodesep=0.25; ranksep=2.2;",
             'node [fontname="Helvetica", fontsize=11];', 'edge [arrowhead=none, color="#555555"];',
             'officer [shape=box, style="rounded,filled", fillcolor="#FFFFFF", penwidth=1.6, '
             'label="«actor»\\nOfficer\\n(read-only user)"];',
             'manager [shape=box, style="rounded,filled", fillcolor="#FFFFFF", penwidth=1.6, '
             'label="«actor»\\nManager\\n(admin)"];',
             'manager -> officer [arrowhead=empty, style=dashed, label="  is a", fontsize=9];',
             "subgraph cluster_sys {", 'label="Port & Container Management System"; fontsize=14; '
             'style="rounded"; color="#444444"; penwidth=1.5;']
    for i, (text, grp) in enumerate(officer):
        lines.append(f'o{i} [shape=ellipse, style=filled, fillcolor="{colors[grp]}", label="{text}"];')
    for i, (text, grp) in enumerate(manager):
        lines.append(f'm{i} [shape=ellipse, style=filled, fillcolor="{colors[grp]}", label="{text}"];')
    lines.append("}")
    for i in range(len(officer)):
        lines.append(f"officer -> o{i};")
    for i in range(len(manager)):
        lines.append(f"manager -> m{i};")
    lines.append("}")
    dot("use_case_diagram", "\n".join(lines))


# --------------------------------------------------------------------------- #
# 2. Class diagram of the whole system
# --------------------------------------------------------------------------- #
def class_diagram() -> None:
    def cls(name, attrs=(), ops=(), fill="#FFFFFF", stereo=""):
        head = (f"«{stereo}»\\n" if stereo else "") + name
        attrs = [x.replace("|", "/") for x in attrs]  # "|" would split a record field
        ops = [x.replace("|", "/") for x in ops]
        a = "\\l".join(attrs) + ("\\l" if attrs else "")
        o = "\\l".join(ops) + ("\\l" if ops else "")
        return f'{name} [fillcolor="{fill}", label="{{{head}|{a}|{o}}}"];'

    body = [
        "digraph G {", "rankdir=TB; nodesep=0.5; ranksep=0.8;",
        'node [shape=record, style=filled, fontname="Helvetica", fontsize=10];',
        'edge [fontname="Helvetica", fontsize=9];',
        # domain
        cls("Ship", ["ship_id: str", "name: str", "captain: str", "max_container_capacity: int",
                     "status: ShipStatus", "container_ids: list"], ["is_full()", "is_active()"], "#E3F2FD"),
        cls("Container", ["container_id: str (4 letters + 7 digits)", "ship_id: str?", "container_type: ContainerType",
                          "weight: float", "status: ContainerStatus"], [], "#E3F2FD"),
        cls("ContainerStatus", ["AT_SEA", "DOCKED", "IN_WAREHOUSE", "IN_CUSTOMS", "CLEARED", "DELIVERED"], [], "#ECEFF1", "enum"),
        cls("ContainerType", ["STANDARD_20FT", "STANDARD_40FT", "REEFER", "HAZARDOUS", "OPEN_TOP"], [], "#ECEFF1", "enum"),
        cls("ShipStatus", ["ACTIVE", "PENDING", "DECOMMISSIONED"], [], "#ECEFF1", "enum"),
        # services + repos
        cls("ShipService", [], ["add_ship()", "update_ship()", "decommission_ship()", "remove_ship()"], "#FFFDE7"),
        cls("ContainerService", [], ["add_container()", "assign_container_to_ship()", "unassign_container()",
                                      "transfer_container_to_ship()", "update_container_status()"], "#FFFDE7"),
        cls("Repository", [], ["add()", "get()", "update()", "delete()", "list_all()"], "#F5F5F5", "interface"),
        cls("InMemoryRepository", [], [], "#F5F5F5"),
        cls("SqliteRepository", ["connection: sqlite3 (port.db)"], [], "#F5F5F5"),
        # storage
        cls("StorageLocation", ["location_id", "zone", "max_containers", "max_weight_kg", "refrigerated"], [], "#FFF3E0"),
        cls("StorageAllocation", ["container_id", "location_id", "allocated_at"], [], "#FFF3E0"),
        cls("StorageActivity", ["activity_id", "action: Allocated | Moved | Released", "actor", "from / to location"], [], "#FFF3E0"),
        cls("StorageManagementService", [], ["add_location()", "allocate_container()", "move_container()",
                                              "release_container()", "list_inventory()"], "#FFFDE7"),
        # customs
        cls("CustomsContainer", ["id (CNT-101)", "ship, type, category", "value, declared, actual", "days in port",
                                  "status: pending | cleared | hold | rejected"], [], "#FCE4EC"),
        cls("CustomsService", [], ["login()", "inspect()", "issue_invoice()", "link_port_container()",
                                   "backup() / restore()", "audit_log()", "set_user_permission()"], "#FFFDE7"),
        cls("CustomsDatabase", ["customs.db: users, containers, inspections,", "invoices, audit_log, settings,",
                                 "user_permissions"], ["verify_user()"], "#FCE4EC"),
        cls("PortLink", [], ["preflight()", "apply()"], "#FCE4EC"),
        # delivery & reports
        cls("DeliveryNote", ["container_id", "truck_id, destination", "status: pending | cleared | delivered | rejected",
                             "delivered_at"], [], "#F1F8E9"),
        cls("DeliveryService", [], ["create_note()", "complete_delivery()", "reject()"], "#FFFDE7"),
        cls("OverviewService", [], ["get_overview()", "monthly_report()", "search_containers()", "export_*_csv()"], "#FFFDE7"),
        # auth
        cls("Session", ["user: User", "access: RolePermissions"], ["login()", "logout()"], "#EDE7F6", "singleton"),
        cls("User", ["username", "role: admin | user"], [], "#EDE7F6"),
        cls("RolePermissions", ["can_view, can_add_ship ...", "can_assign, can_reset ..."], ["from_role()"], "#EDE7F6"),
        # edges
        "Ship -> Container [label=\"1 .. *  carries\", arrowhead=none, taillabel=\"1\", headlabel=\"0..*\"];",
        "Ship -> ShipStatus [arrowhead=vee, style=dashed];",
        "Container -> ContainerStatus [arrowhead=vee, style=dashed];",
        "Container -> ContainerType [arrowhead=vee, style=dashed];",
        "ShipService -> Repository [arrowhead=vee, style=dashed, label=\"uses\"];",
        "ContainerService -> Repository [arrowhead=vee, style=dashed, label=\"uses\"];",
        "InMemoryRepository -> Repository [arrowhead=empty, style=dashed];",
        "SqliteRepository -> Repository [arrowhead=empty, style=dashed];",
        "StorageManagementService -> ContainerService [arrowhead=vee];",
        "StorageManagementService -> StorageLocation [arrowhead=vee, label=\"manages\"];",
        "StorageManagementService -> StorageAllocation [arrowhead=vee];",
        "StorageManagementService -> StorageActivity [arrowhead=vee, label=\"logs\"];",
        "StorageAllocation -> Container [arrowhead=vee, style=dashed];",
        "CustomsService -> CustomsDatabase [arrowhead=vee, label=\"stores in\"];",
        "CustomsDatabase -> CustomsContainer [arrowhead=odiamond, label=\"1..*\"];",
        "CustomsService -> PortLink [arrowhead=vee];",
        "PortLink -> ContainerService [arrowhead=vee];",
        "PortLink -> StorageManagementService [arrowhead=vee];",
        "DeliveryService -> DeliveryNote [arrowhead=odiamond, label=\"0..*\"];",
        "DeliveryService -> Repository [arrowhead=vee, style=dashed];",
        "OverviewService -> Repository [arrowhead=vee, style=dashed];",
        "OverviewService -> CustomsService [arrowhead=vee];",
        "Session -> User [arrowhead=vee];",
        "Session -> RolePermissions [arrowhead=vee];",
        "Session -> CustomsService [arrowhead=vee, label=\"opens\"];",
        "}",
    ]
    dot("class_diagram_system", "\n".join(body))


# --------------------------------------------------------------------------- #
# 3. Activity diagrams (graphviz)
# --------------------------------------------------------------------------- #
ACT_HEAD = ('digraph G {\nrankdir=TB; nodesep=0.45; ranksep=0.45;\n'
            'node [fontname="Helvetica", fontsize=10, shape=box, style="rounded,filled", fillcolor="#E3F2FD"];\n'
            'edge [fontname="Helvetica", fontsize=9];\n'
            'start [shape=circle, label="", width=0.25, style=filled, fillcolor=black];\n'
            'end [shape=doublecircle, label="", width=0.25, style=filled, fillcolor=black];\n')


def activity_customs() -> None:
    d = ACT_HEAD + '''
a1 [label="Officer selects container"];
a2 [label="Container docked?", shape=diamond, fillcolor="#FFF9C4"];
a3 [label="Show error:\\ncontainer still at sea", fillcolor="#FFCDD2"];
a4 [label="Enter checks\\n(documents, seal, labels, prohibited goods)"];
a5 [label="Evaluate rules", fillcolor="#E8F5E9"];
a6 [label="Prohibited goods?", shape=diamond, fillcolor="#FFF9C4"];
a7 [label="Any check failed or\\nweight over tolerance?", shape=diamond, fillcolor="#FFF9C4"];
r1 [label="Status = REJECTED", fillcolor="#FFCDD2"];
r2 [label="Status = HOLD", fillcolor="#FFE0B2"];
r3 [label="Status = CLEARED", fillcolor="#C8E6C9"];
a8 [label="Save inspection + audit log"];
a9 [label="Update linked port container\\n(release warehouse slot first)"];
a10 [label="Cleared?", shape=diamond, fillcolor="#FFF9C4"];
a11 [label="Issue invoice\\n(duty + inspection + storage + VAT)"];
start -> a1 -> a2;
a2 -> a3 [label="no"]; a3 -> end;
a2 -> a4 [label="yes"]; a4 -> a5 -> a6;
a6 -> r1 [label="yes"]; a6 -> a7 [label="no"];
a7 -> r2 [label="yes"]; a7 -> r3 [label="no"];
r1 -> a8; r2 -> a8; r3 -> a8;
a8 -> a9 -> a10;
a10 -> a11 [label="yes"]; a10 -> end [label="no"];
a11 -> end;
}'''
    dot("activity_customs_inspection", d)


def activity_delivery() -> None:
    d = ACT_HEAD + '''
b1 [label="Manager opens Delivery page"];
b2 [label="Select container"];
b3 [label="Status CLEARED\\nby customs?", shape=diamond, fillcolor="#FFF9C4"];
b4 [label="Show error:\\nmust be cleared first", fillcolor="#FFCDD2"];
b5 [label="Create delivery note\\n(truck, destination)"];
b6 [label="Rejected by customs?", shape=diamond, fillcolor="#FFF9C4"];
b7 [label="Stop: cannot deliver", fillcolor="#FFCDD2"];
b8 [label="Complete delivery\\n(note = delivered, save in SQLite)", fillcolor="#C8E6C9"];
b9 [label="Container status = DELIVERED"];
start -> b1 -> b2 -> b3;
b3 -> b4 [label="no"]; b4 -> end;
b3 -> b5 [label="yes"]; b5 -> b6;
b6 -> b7 [label="yes"]; b7 -> end;
b6 -> b8 [label="no"]; b8 -> b9 -> end;
}'''
    dot("activity_delivery_exit", d)


def container_states() -> None:
    d = '''digraph G {
rankdir=LR; nodesep=0.6; ranksep=0.9;
node [fontname="Helvetica", fontsize=11, shape=box, style="rounded,filled", fillcolor="#E3F2FD"];
edge [fontname="Helvetica", fontsize=9];
start [shape=circle, label="", width=0.25, style=filled, fillcolor=black];
end [shape=doublecircle, label="", width=0.25, style=filled, fillcolor=black];
AT_SEA; DOCKED; IN_WAREHOUSE; IN_CUSTOMS; CLEARED [fillcolor="#C8E6C9"]; DELIVERED [fillcolor="#C8E6C9"];
start -> AT_SEA;
AT_SEA -> DOCKED [label="arrive"];
DOCKED -> AT_SEA [label="depart"];
DOCKED -> IN_WAREHOUSE [label="allocate"];
DOCKED -> IN_CUSTOMS [label="hold / reject"];
IN_WAREHOUSE -> DOCKED [label="release"];
IN_WAREHOUSE -> CLEARED [label="customs clears"];
IN_CUSTOMS -> DOCKED;
IN_CUSTOMS -> CLEARED [label="customs clears"];
CLEARED -> DELIVERED [label="truck exit"];
DELIVERED -> end;
}'''
    dot("state_container_lifecycle", d)


# --------------------------------------------------------------------------- #
# 4. Sequence diagrams (matplotlib)
# --------------------------------------------------------------------------- #
def sequence(name: str, title: str, actors: list[str], steps: list[tuple]) -> None:
    """steps: (from_idx, to_idx, text, kind) kind: 'call' | 'return' | 'note'."""
    n = len(actors)
    gap, top = 3.1, 0.0
    step_h = 0.85
    height = 2.6 + step_h * len(steps)
    fig, ax = plt.subplots(figsize=(max(7.5, gap * n), height * 0.62))
    ax.set_xlim(-1.6, gap * (n - 1) + 1.6)
    ax.set_ylim(-(height - 1.2), 1.6)
    ax.axis("off")
    ax.set_title(title, fontsize=13, fontweight="bold", pad=10)
    bottom = -(height - 1.6)
    for i, a in enumerate(actors):
        x = i * gap
        ax.text(x, 0.6, a, ha="center", va="center", fontsize=10, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.4", fc="#E3F2FD", ec="#1565C0"))
        ax.plot([x, x], [0.2, bottom], color="#90A4AE", lw=1, ls=(0, (5, 4)), zorder=0)
    y = -0.6
    for k, (a, b, text, kind) in enumerate(steps, 1):
        xa, xb = a * gap, b * gap
        label = f"{k}. {text}"
        if kind == "note":
            ax.text((xa + xb) / 2, y, text, ha="center", va="center", fontsize=8.5, style="italic",
                    bbox=dict(boxstyle="round", fc="#FFF9C4", ec="#F9A825"))
        elif a == b:
            ax.annotate("", xy=(xa + 0.02, y - 0.25), xytext=(xa + 0.55, y - 0.25),
                        arrowprops=dict(arrowstyle="-|>", color="#333", lw=1.1))
            ax.plot([xa, xa + 0.55, xa + 0.55], [y, y, y - 0.25], color="#333", lw=1.1)
            ax.text(xa + 0.7, y - 0.1, label, ha="left", va="center", fontsize=8.5)
        else:
            ls = (0, (4, 3)) if kind == "return" else "-"
            ax.annotate("", xy=(xb, y), xytext=(xa, y),
                        arrowprops=dict(arrowstyle="-|>" if kind != "return" else "->", color="#333",
                                        lw=1.1, linestyle=ls))
            ax.text((xa + xb) / 2, y + 0.17, label, ha="center", va="bottom", fontsize=8.5)
        y -= step_h
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png", dpi=130)
    plt.close(fig)


def sequences() -> None:
    sequence("sequence_login", "Sequence: sign in", ["User", "LoginDialog", "Session", "CustomsService", "customs.db"], [
        (0, 1, "enter username + password", "call"),
        (1, 2, "login(username, password)", "call"),
        (2, 2, "open DB once, seed demo data once", "call"),
        (2, 3, "login(username, password)", "call"),
        (3, 4, "verify_user() - PBKDF2 compare", "call"),
        (4, 3, "account (role) / none", "return"),
        (3, 2, "account or error + audit entry", "return"),
        (2, 2, "manager -> admin, officer -> user", "call"),
        (2, 1, "True / False", "return"),
        (1, 0, "open main window / show error", "return"),
    ])
    sequence("sequence_allocate_storage", "Sequence: allocate a container to a warehouse",
             ["Manager", "StorageView", "StorageService", "ContainerService", "StorageRepo"], [
        (0, 1, "choose container + location, press Allocate", "call"),
        (1, 2, "allocate_container(id, location, actor)", "call"),
        (2, 3, "get_container(id)", "call"),
        (3, 2, "Container", "return"),
        (2, 2, "check: status, slots, weight, reefer, hazard rules", "call"),
        (2, 4, "add_allocation() + add_activity()", "call"),
        (2, 3, "update_container_status(IN_WAREHOUSE)", "call"),
        (2, 1, "allocation / error", "return"),
        (1, 0, "refresh table, show message", "return"),
    ])
    sequence("sequence_delivery", "Sequence: complete delivery (truck exit)",
             ["Manager", "DeliveryView", "DeliveryService", "ContainerRepo", "port.db"], [
        (0, 1, "choose cleared container, enter truck + destination", "call"),
        (1, 2, "complete_delivery(id, truck, destination)", "call"),
        (2, 3, "get(id) - must be CLEARED", "call"),
        (3, 2, "Container", "return"),
        (2, 4, "save delivery note (status = delivered)", "call"),
        (2, 3, "update(status = DELIVERED)", "call"),
        (2, 1, "DeliveryNote", "return"),
        (1, 0, "show note as delivered", "return"),
    ])


if __name__ == "__main__":
    use_case()
    class_diagram()
    activity_customs()
    activity_delivery()
    container_states()
    sequences()
    print("diagrams written to", OUT)
