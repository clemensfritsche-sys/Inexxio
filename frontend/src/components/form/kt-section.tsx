/**
 * Der Abschnitt der Konto-Seite (Gestaltung der Website, Stile `.kt-*` in `app/globals.css`):
 * links Titel und Satz, rechts die Sache. Die Felder darin sind die des ganzen ERP
 * (`form/field`: `Field` · `SelectField` · `DayField` – dieselbe Form wie hier).
 */

/** Ein Abschnitt: links Titel und ein Satz (darunter z. B. «Gespeichert»), rechts die Sache. */
export function KtSection({ id, title, text, aside, children }: {
  id: string; title: string; text: string; aside?: React.ReactNode; children: React.ReactNode;
}) {
  return (
    <section className="kt-sec" id={id} aria-labelledby={`${id}-h`}>
      <div className="kt-sec-h">
        <h2 id={`${id}-h`}>{title}</h2>
        <p>{text}</p>
        {aside && <div>{aside}</div>}
      </div>
      <div className="kt-body">{children}</div>
    </section>
  );
}
