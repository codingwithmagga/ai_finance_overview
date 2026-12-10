# Paperless-ngx

The app can read documents such as receipts and contracts from a separate
[Paperless-ngx](https://docs.paperless-ngx.com/) instance. The connection is
optional and off by default; everything else works without it. The app never
writes to Paperless.

## Set up a read-only user

Give the app its own Paperless user, never an administrator or superuser:

1. In Paperless, open *Settings* → *Users & Groups* and create a user, for
   example `finanzuebersicht`, without the *Superuser* and *Staff* flags.
2. Give it only the *View* permission for documents, and for correspondents,
   document types, tags, and custom fields as far as the app should see them.
   No *Add*, *Change*, or *Delete* permission. Depending on the Paperless
   version, the user also needs *View* on *UI Settings* to load the web
   interface; this matters only if it signs in there to create its token.
3. Decide which documents the user sees. Documents without an owner are
   visible to every user with the *View* permission; documents owned by
   someone else only if they are shared with this user (the document's
   permissions, or bulk editing). A workflow that assigns *View* to the user
   shares new documents automatically.
4. Create the user's API token, in one of two ways:
   - Sign in as that user, open *My Profile* in the user menu, and create the
     token under *API Auth Token*.
   - Or, as an administrator on the server, without signing in as that user
     (adjust the container or service name to your installation):

     ```bash
     docker compose exec webserver python3 manage.py drf_create_token finanzuebersicht
     ```

A token of this user can only read what the user may see, even if it leaks.
Creating a new token makes the old one invalid at once; save the new one in the
app.

## Connect

Open **Einstellungen** in the app:

1. Switch on **Verbindung einschalten**.
2. Enter the base address, for example `http://localhost:8010`, or with a path
   such as `https://paperless.example/paperless` if Paperless runs below one.
3. Paste the token and save. It goes into the keyring of the desktop, next to
   the database key, and is never shown again.
4. **Verbindung testen** shows the Paperless version and the number of documents
   the user may see.

- An address on this computer (`localhost`, `127.0.0.0/8`, `::1`) is accepted at
  once. Any other address needs `https://` and a valid certificate for exactly
  that name, and the app asks for a confirmation before it sends the token
  there. Plain `http://` to another computer is always refused. Names are not
  resolved: a name that points to this computer still counts as another one.
- Changing the address removes the stored token unless a new one is entered at
  the same time, so that a token never reaches another instance.
- **Token entfernen** deletes the token from the keyring.
- The demo mode keeps its own token, under the keyring service
  `finance-overview-demo`.

## Linking documents

A document can be linked to a transaction (in its details), a confirmed
recurring series, or a contract (both under **Dokumente**). Enter the number
of the document, which Paperless shows in its address
(`…/documents/123/details`), and choose the kind. The app keeps the title, the
date, and the checksum of the document, never its content, and shows them while
Paperless is off or unreachable. **In Paperless öffnen** opens the document in
a new tab, directly from the browser. A document that Paperless no longer shows
to the app's user is marked **Fehlt in Paperless**; its link stays until it is
removed by hand. Removing a link never changes anything in Paperless.

## Requirements

Paperless-ngx must support API version 10. An older instance gets a clear
error. The app follows no redirects: if Paperless redirects, for example from
`http://` to `https://`, enter the final address.

## Errors

| Message | Usual cause |
| --- | --- |
| Paperless ist nicht erreichbar | Paperless is not running, or the address or port is wrong |
| Paperless hat nicht rechtzeitig geantwortet | Paperless is overloaded or a firewall drops the connection |
| Das Zertifikat von Paperless ließ sich nicht prüfen | Self-signed certificate or a different name in it |
| Paperless leitet auf eine andere Adresse weiter | Enter the final address |
| Paperless lehnt das Token ab | The token was deleted or regenerated |
| Der Paperless-Benutzer darf keine Dokumente ansehen | The user lacks the *View* permission |
| Unter dieser Adresse antwortet kein Paperless | The path is missing or wrong |
| Diese Paperless-Version wird nicht unterstützt | Paperless is older than API version 10 |
| Paperless kennt kein Dokument mit dieser Nummer | Wrong number, or the document is not shared with the app's user |

If the test succeeds but shows 0 documents, the user sees none: share documents
with it (step 3 above).
