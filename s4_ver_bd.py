"""Sesión 4 · P2. Enseña qué hay guardado en memoria.db (preferencias) y en hilos.db (hilos)."""
import sqlite3

print("== memoria.db (store: preferencias por cliente) ==")
with sqlite3.connect("memoria.db") as con:
    filas = con.execute("SELECT prefix, key, value FROM store").fetchall()
    for prefix, key, value in filas:
        print(f"  {prefix} | {key} = {value}")
    if not filas:
        print("  (vacío)")

print("\n== hilos.db (checkpointer: conversaciones) ==")
with sqlite3.connect("hilos.db") as con:
    filas = con.execute("SELECT thread_id, COUNT(*) FROM checkpoints GROUP BY thread_id").fetchall()
    for thread_id, n in filas:
        print(f"  hilo {thread_id}: {n} checkpoints")
    if not filas:
        print("  (vacío)")
