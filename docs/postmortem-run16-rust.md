# Postmortem — Run16 (Rust), RimWorld, 220 turnos

**Resultado**: colonia fundada y camas construidas, pero colapso el dia 4 (hambre + crisis mentales + canibalismo). El agente reinicio la partida por su cuenta al llegar al limite de turnos.

## Que funciono (Rust)
- 0 fallos de parseo en 220 turnos (reparador de JSON: comilla suelta tras numero, `"x":N,M`).
- Flujo completo desde el menu: escenario, personajes con verificacion contra la lista completa (8 tiradas, descarta "Psicopata + Canibal"), terreno, aterrizaje.
- Ordenes correctas de dia 1: almacen, caza de herbivoros (evita boomalopes), talar, muros 5x5 por arrastre, camas.
- Rescate ordenado al primer colono caido (clic en colono + clic derecho sobre el caido).
- Detector de estancamiento: 6 inyecciones; auditors: 20 (9 con correccion). Bucle a ~5 s/turno (Python: ~20 s).

## Que fallo (causa raiz)
1. **Economia de comida**: la caza y la recoleccion llegaron tarde; el dia 2 ya habia inanicion. Regla: comida para 3+ dias el dia 1, antes de gastar madera en muros.
2. **Rasgos**: Poppy era canibal; se comio a Arle caido y desencadeno la cadena. Regla: verificar rasgos antes de confirmar el equipo.
3. **Techo**: muros sin area de techo y sin mesa -> penalizaciones de animo -> shock y catatonia. Regla: camas bajo techo y mesa el dia 2.
4. **Reinicio por decision propia** ante la crisis: prohibido mientras haya colonos vivos; x1 + comida + esperar.
5. Detector de estancamiento disparaba en las tiradas del dado (falso positivo): corregido en c8b633b.

## Cambios
- Manual del agente (`~/.config/dextera/apps/rimworld.md`): reglas duras de supervivencia (comida, rasgos, techo, rescate, crisis).
- `lessons.json`: 3 lecciones nuevas.
- Siguiente prueba: misma partida desde cero con estas reglas; metrica de exito: dia 5 con todos vivos, camas bajo techo y comida >= 10 comidas.
