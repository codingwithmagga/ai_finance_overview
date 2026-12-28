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

## Suggested receipts

The details of a transaction list **Vorgeschlagene Belege**: documents from
Paperless that may belong to it. The app searches the documents dated up to 14
days before or after the purchase date, or the booking date if there is none,
for the amount; for a payment of a confirmed yearly series it looks 45 days
around it, because yearly invoices often come early. For a card payment in
another currency it also looks for the original amount.

Each suggestion says what matched (the amount, the correspondent or the name
in the document, and the date) and shows the text around the amount. A date
alone is never enough. Nothing is linked by itself:

- **Als Beleg verknüpfen** links the document as a receipt. The app remembers
  its correspondent for the counterparty and ranks it higher next time.
- **Passt nicht** hides the document for this transaction for good.

A document that is already linked elsewhere is shown with a notice, not
hidden.

### Exclude bank statements

A bank statement lists every amount, counterparty, and date and would always
come first. Under **Einstellungen** → **Belegvorschläge**, tick the Paperless
tags or document types of such documents, for example *Kontoauszug*. The list
comes from Paperless, so the connection has to work to choose. The same place
sets the days searched around the date, for ordinary and for yearly payments.

The app needs the *View* permission for tags and document types to list them,
and for correspondents to compare their names (step 2 above). It reads the
content of the documents it finds only to check them, and stores none of it.

## Contract documents

A contract's **Dokumente** list **Mögliche Vertragsdokumente**: documents from
Paperless whose correspondent is the provider, or whose title or text names
the provider or the contract. The search uses the names only, never an amount
or a date window. Each suggestion says what matched and shows the text around
the name.

- Under **Einstellungen** → **Vertragsdokumente**, tick the tags or document
  types that mark contracts in Paperless, for example *Vertrag* or *Police*.
  Then only documents with one of them are suggested. Without a choice, any
  document may be one. Documents excluded from receipt suggestions, such as
  bank statements, are left out here too.
- **Als Vertragsdokument verknüpfen** links the document to the contract and
  then shows the values it states. **Werte übernehmen** next to a linked
  document does the same later.

### Values from a contract document

The app reads the text that Paperless recognized in the document (its OCR
result) and looks for labelled values: the contract number
(*Vertragsnummer*, *Versicherungsnummer*), the start (*Vertragsbeginn*), the
end (*Vertragsende*, *endet am*), the minimum term (*Mindestlaufzeit*), the
renewal (*verlängert sich um …*, *auf unbestimmte Zeit*), the notice period
(*Kündigungsfrist*), the price with its currency (*Monatsbeitrag*, *Prämie*,
*Grundgebühr*), and the payment interval (*Zahlungsweise*). Dates may have
typical OCR errors such as `O1.03.2026`; impossible dates and two-digit years
are not read.

- Each value is shown with the passage it came from. Values that the contract
  does not have yet are ticked; values that differ from what was entered are
  not ticked and say what they would replace. Nothing is saved until
  **Ausgewählte übernehmen**.
- A value the document does not state stays empty and is marked as not
  found. A value it states differently in several places, such as two start
  dates, stays empty and is marked as ambiguous, with each passage.
- The rules are transparent; no AI model reads documents. Only the first 100 000
  characters of a document are read, its text is shown as plain text, and
  nothing of it is stored.

The app needs the *View* permission for correspondents to find documents by
their correspondent (step 2 above).

## Transactions without proof

Under **Kategorien**, tick **Braucht Beleg** for the categories whose expenses
need a receipt, for example insurance, repairs, health costs, or donations.
Their subcategories need one too. **Ohne Beleg** then lists the booked
expenses of these categories from 50,00 on (in the currency of each
transaction; the minimum can be changed and saved as the default) that have no
linked document. A document linked to the series of a payment, or to the
contract it pays for, counts as well. Transfers and pending transactions never
appear; income only on request.

- **Belege suchen** opens the details with the suggested receipts.
- **Kein Beleg nötig** asks for a short reason and removes the transaction
  from the list. Its details show the reason and undo it.

Below, the page lists running contracts and active series without a linked
contract document. A series that pays for a contract appears with the contract
only, and a contract document linked to either covers both.

The list uses the stored links only and works without Paperless.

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
