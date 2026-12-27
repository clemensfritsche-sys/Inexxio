-- Was Dev behält, wenn der Inhalt der Produktion kommt (scripts/copy-prod-to-dev.sh) – gemerkt, bevor Dev geleert wird,
-- wieder eingesetzt von scripts/dev-adapt.sql. Erkannt wird Personal am Namen, eine eigene Gesellschaft an Name und
-- Rechtsform: die Nummern sind auf beiden Seiten verschieden.
CREATE TEMP TABLE keep_staff ON COMMIT DROP AS
  SELECT object_id, id, lower(trim(first_name)) AS first, lower(trim(last_name)) AS last,
         email, firebase_uid, photo_url, last_sign_in_provider, last_login_at, sessions_since
  FROM user_profiles WHERE role IN ('admin', 'employee');

CREATE TEMP TABLE keep_passkeys ON COMMIT DROP AS
  SELECT c.* FROM webauthn_credentials c JOIN keep_staff k ON k.id = c.user_id WHERE c.is_active;

CREATE TEMP TABLE keep_firms ON COMMIT DROP AS
  SELECT object_id, lower(company_name) AS name, lower(legal_form) AS form, email FROM company_settings WHERE is_own;

CREATE TEMP TABLE keep_mailboxes ON COMMIT DROP AS
  SELECT * FROM mailboxes WHERE is_active;
