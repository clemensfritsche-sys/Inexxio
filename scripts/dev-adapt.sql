-- Der Inhalt der Produktion steht in Dev – jetzt bekommt Dev zurück, womit man sich dort anmeldet und schreibt
-- (gemerkt von scripts/dev-keep.sql), und verliert, was nur zur Produktion gehört: ihre Anmeldungen und ihre Postfächer.
-- Läuft in derselben Transaktion wie das Einspielen (scripts/copy-prod-to-dev.sh).
SET LOCAL search_path = public;
SELECT set_config('inexxio.actor', json_build_object('kind', 'system', 'id', NULL, 'source', 'job',
                                                     'request', gen_random_uuid())::text, true);

-- Wer hier wer ist: Personal mit demselben Namen.
CREATE TEMP TABLE same_staff ON COMMIT DROP AS
  SELECT p.object_id, p.id, k.object_id AS dev_object_id, k.id AS dev_id, p.role
  FROM user_profiles p JOIN keep_staff k ON k.first = lower(trim(p.first_name)) AND k.last = lower(trim(p.last_name))
  WHERE p.role IN ('admin', 'employee');
CREATE TEMP TABLE same_firms ON COMMIT DROP AS
  SELECT c.object_id, k.object_id AS dev_object_id, k.email
  FROM company_settings c JOIN keep_firms k ON k.name = lower(c.company_name) AND k.form = lower(c.legal_form)
  WHERE c.is_own;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM same_staff GROUP BY object_id HAVING count(*) > 1)
     OR EXISTS (SELECT 1 FROM same_staff GROUP BY dev_object_id HAVING count(*) > 1) THEN
    RAISE EXCEPTION 'Abbruch: beim Personal gibt es denselben Namen zweimal – wer wer ist, ist nicht eindeutig.';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM same_staff s JOIN keep_staff k ON k.object_id = s.dev_object_id
                 WHERE s.role = 'admin' AND k.firebase_uid NOT LIKE 'mail:%') THEN
    RAISE EXCEPTION 'Abbruch: kein Admin der Produktion hat auf Dev eine Anmeldung – niemand käme danach hinein.';
  END IF;
END $$;

-- 1 · Die Anmeldungen der Produktion gelten hier nicht: jede Person ist ein Kontakt, bis sie sich auf Dev anmeldet
--     (dieselbe Form wie services/people.contact_uid). An sie geht von Dev auch keine Mail (services/mailbox.may_reach).
UPDATE user_profiles SET firebase_uid = left('mail:' || coalesce(lower(email), object_id::text), 128),
                         last_login_at = NULL, last_sign_in_provider = NULL
  WHERE firebase_uid NOT LIKE 'mail:%';
DELETE FROM webauthn_challenges;
DELETE FROM webauthn_credentials;

-- 2 · Eine Adresse, mit der sich auf Dev das Personal anmeldet, kann in der Produktion an jemand anderem stehen: dort weg.
UPDATE user_profiles p SET email = NULL, firebase_uid = 'mail:' || p.object_id
  FROM keep_staff k JOIN same_staff s ON s.dev_object_id = k.object_id
  WHERE lower(p.email) = lower(k.email) AND p.object_id <> s.object_id;
UPDATE user_profiles p SET email = k.email, firebase_uid = k.firebase_uid, photo_url = k.photo_url,
       last_sign_in_provider = k.last_sign_in_provider, last_login_at = k.last_login_at, sessions_since = k.sessions_since
  FROM keep_staff k JOIN same_staff s ON s.dev_object_id = k.object_id WHERE p.object_id = s.object_id;
INSERT INTO webauthn_credentials (user_id, credential_id, public_key, sign_count, rp_id, device_name, backed_up,
                                  last_used_at, is_active, created_at, updated_at)
  SELECT s.id, c.credential_id, c.public_key, c.sign_count, c.rp_id, c.device_name, c.backed_up,
         c.last_used_at, c.is_active, c.created_at, c.updated_at
  FROM keep_passkeys c JOIN same_staff s ON s.dev_id = c.user_id;

-- 3 · Postfächer: die der Produktion weg (ihr Schlüssel gehört ihr), die von Dev wieder her – an den neuen Nummern.
--     Dass eine Mail im Gmail der Produktion liegt, bleibt stehen (sonst gälte sie als nicht gesendet,
--     communication._FAILED), aber an einem Postfach, das es hier nicht gibt.
UPDATE message_copies SET channel = left('prod:' || channel, 20);
DELETE FROM mailboxes;
UPDATE company_settings c SET email = coalesce((SELECT f.email FROM same_firms f WHERE f.object_id = c.object_id), '')
  WHERE c.is_own;
INSERT INTO mailboxes (channel, address, owner_object_id, token, history_id, problem, synced_at, watch_until,
                       is_active, created_at, updated_at)
  SELECT m.new_channel, m.address, o.object_id, m.token, m.history_id, m.problem, m.synced_at, m.watch_until,
         true, m.created_at, m.updated_at
  FROM (SELECT b.*, 'c' || f.object_id AS new_channel FROM keep_mailboxes b JOIN same_firms f ON b.channel = 'c' || f.dev_object_id
        UNION ALL
        SELECT b.*, 'u' || s.object_id FROM keep_mailboxes b JOIN same_staff s ON b.channel = 'u' || s.dev_object_id) m
  JOIN same_staff o ON o.dev_object_id = m.owner_object_id;

-- 4 · Was in der Produktion noch hinausmuss oder bezahlt wird, erledigt die Produktion – nie ein zweites Mal von hier.
UPDATE messages SET outgoing = false WHERE outgoing;
UPDATE web_orders SET session_id = NULL WHERE order_id IS NULL AND session_id IS NOT NULL;
