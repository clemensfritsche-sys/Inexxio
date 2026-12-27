# Schweizer Servicenummern richtig gruppiert (27.12.2026)

**Befund:** Beim Übertragen der Anbieter stand «+41 80 086 80 86» statt «+41 800 86 80 86». `services/phone` gruppierte jede
Schweizer Nummer nach einer zweistelligen Vorwahl; 0800, 084x und 090x haben eine dreistellige Kennzahl. Die Ziffern stimmten.

**Gebaut:** eigene Gruppen (3, 2, 2, 2) für diese Nummern, an der einen Stelle (`phone.display`). Test:
`tests/test_people_contact.py`.

**Bestehende Nummern:** gespeichert ist die alte Schreibweise bei drei Personen; sie werden über Vorschläge neu gespeichert, keine
Migration.
