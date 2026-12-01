/** German UI text. Placeholders such as {count} are filled in by `t`. */
export const de = {
  'app.title': 'Finanzübersicht',
  'start.heading': 'Import',
  'start.description':
    'Kontoauszüge hinzufügen, Vorschau prüfen, Import bestätigen. Deine Daten bleiben auf diesem Rechner.',
  'health.checking': 'Verbindung wird geprüft …',
  'health.ready': 'Die Anwendung ist bereit.',
  'health.unreachable': 'Der lokale Server ist nicht erreichbar.',

  'files.label': 'Kontoauszugsdateien',
  'files.drop': 'camt.052-Dateien (XML oder ZIP) hierher ziehen',
  'files.choose': 'Dateien auswählen',
  'files.heading': 'Ausgewählte Dateien',

  'card.reading': 'Vorschau wird erstellt …',
  'card.account': 'Konto',
  'card.account.detected': 'Konto (an der IBAN erkannt):',
  'card.account.new': 'Neues Konto anlegen',
  'card.confirm': 'Import bestätigen',
  'card.confirming': 'Wird gespeichert …',
  'card.cancel': 'Abbrechen',
  'card.cancel.label': 'Import von {file} abbrechen',
  'card.close': 'Ausblenden',
  'card.close.label': '{file} ausblenden',
  'card.retry': 'Erneut prüfen',
  'card.imported': 'Importiert. Umsätze aus diesem Import: {count}',
  'card.undecided': 'Noch zu entscheiden: {count}',
  'card.nothing': 'Alles ist bereits vorhanden, es gibt nichts zu importieren.',
  'card.unconfirmed':
    'Prüfe unter „Frühere Importe“, ob der Import gespeichert wurde, bevor du erneut bestätigst.',
  'card.blocked': 'So kann nicht importiert werden.',

  'preview.count.new': 'Neu: {count}',
  'preview.count.present': 'Bereits vorhanden: {count}',
  'preview.count.uncertain': 'Unklar: {count}',
  'preview.count.pending': 'Vorgemerkt: {count}',
  'preview.replaced':
    'Vorgemerkte Umsätze dieses Kontos, die ersetzt werden: {count}',
  'preview.balance.verified': 'Salden stimmen (geprüfte Berichte: {count}).',
  'preview.balance.not_verifiable':
    'Bericht {report}: Die Salden können nicht geprüft werden.',
  'preview.balance.mismatch':
    'Bericht {report}: Die Salden passen nicht zu den Umsätzen, Differenz {difference}.',
  'preview.balance.mismatch.next':
    'Exportiere die Datei neu bei der Bank und füge sie erneut hinzu.',
  'preview.notice.batch_not_split':
    'Eine Sammelbuchung konnte nicht aufgeteilt werden und erscheint als ein Umsatz ({location}).',
  'preview.section.new': 'Neu ({count})',
  'preview.section.present': 'Bereits vorhanden ({count})',
  'preview.section.pending': 'Vorgemerkt ({count})',
  'preview.table.new': 'Neue Umsätze',
  'preview.table.present': 'Bereits vorhandene Umsätze',
  'preview.table.pending': 'Vorgemerkte Umsätze',
  'preview.uncertain.heading': 'Unklare Umsätze',
  'preview.uncertain.explanation':
    'Diese Umsätze ähneln gespeicherten. Entscheide bei jedem, ob er schon vorhanden ist.',
  'preview.uncertain.group': 'Entscheidung zu {entry}',
  'preview.uncertain.same': 'Schon vorhanden als {entry}',
  'preview.uncertain.new': 'Ist ein neuer Umsatz',

  'column.date': 'Datum',
  'column.counterparty': 'Gegenpartei',
  'column.purpose': 'Verwendungszweck',
  'column.amount': 'Betrag',
  'column.account': 'Konto',
  'column.type': 'Art',
  'column.file': 'Datei',
  'column.imported': 'Importiert am',
  'column.transactions': 'Umsätze',
  'column.actions': 'Aktion',
  'column.lastImport': 'Letzter Import',
  'column.periods': 'Abgedeckter Zeitraum',

  'location.file': 'Datei {value} im Archiv',
  'location.entry': 'Buchung {value}',
  'location.line': 'Zeile {value}',
  'location.column': 'Spalte {value}',
  'location.element': 'Element {value}',
  'location.label': 'Fundstelle: {location}',

  'overview.loading': 'Konten und Importe werden geladen',
  'overview.retry': 'Erneut laden',
  'overview.failed': 'Konten und Importe konnten nicht geladen werden',

  'accounts.heading': 'Konten',
  'accounts.empty': 'Noch keine Konten.',
  'accounts.create': 'Konto anlegen',
  'accounts.name': 'Name',
  'accounts.type': 'Art',
  'accounts.type.checking': 'Girokonto',
  'accounts.type.credit_card': 'Kreditkarte',
  'accounts.type.settlement': 'Verrechnungskonto',
  'accounts.type.securities': 'Depot',
  'accounts.never': 'Noch nie importiert',
  'accounts.unknown': 'Unbekanntes Konto',
  'accounts.gap':
    '{account}: Für {periods} wurde nichts importiert. Exportiere diesen Zeitraum bei der Bank und importiere die Datei.',

  'history.heading': 'Frühere Importe',
  'history.empty': 'Noch keine Importe.',
  'history.undo': 'Rückgängig',
  'history.undo.label': 'Import {file} vom {date} rückgängig machen',

  'undo.title': 'Import rückgängig machen?',
  'undo.loading': 'Folgen werden ermittelt',
  'undo.effect': 'Das passiert mit den Umsätzen dieses Imports:',
  'undo.removed': 'Entfernt werden: {count}',
  'undo.kept':
    'Erhalten bleiben: {count} (sie stehen auch in einem späteren Import)',
  'undo.discard':
    'Von Hand geänderte Umsätze: {count}. Ihre Änderungen verwerfen',
  'undo.confirm': 'Import rückgängig machen',
  'undo.cancel': 'Abbrechen',

  'dialog.cancel': 'Abbrechen',

  'error.unreachable.message': 'Der lokale Server ist nicht erreichbar.',
  'error.unreachable.next':
    'Starte die Anwendung neu und versuche es noch einmal.',
  'error.invalid_response.message':
    'Der Server hat eine unerwartete Antwort geschickt.',
  'error.invalid_response.next':
    'Starte die Anwendung neu und lade die Seite neu.',
  'error.server.message': 'Der Server meldet den Fehler {status}.',
  'error.server.next':
    'Versuche es noch einmal; hilft das nicht, starte die Anwendung neu.',
  'error.empty_file.message': 'Die Datei ist leer.',
  'error.empty_file.next':
    'Exportiere sie neu bei der Bank und füge sie wieder hinzu.',
  'error.unreadable_file.message': 'Die Datei lässt sich nicht lesen.',
  'error.unreadable_file.next': 'Füge sie noch einmal hinzu.',
  'error.account_not_found.message': 'Dieses Konto gibt es nicht mehr.',
  'error.account_not_found.next': 'Wähle ein anderes Konto.',
  'error.account_required.message':
    'Die Datei verrät nicht, zu welchem Konto sie gehört.',
  'error.account_required.next': 'Wähle ein Konto oder lege eines an.',
  'error.account_mismatch.message':
    'Die Datei passt nicht zu diesem Konto: Sie gehört zu einem anderen Konto.',
  'error.account_mismatch.next': 'Wähle das passende Konto.',
  'error.several_accounts.message':
    'Die Datei enthält Berichte zu mehreren Konten oder teils ohne IBAN.',
  'error.several_accounts.next':
    'Exportiere jedes Konto einzeln und füge die Dateien hinzu.',
  'error.preview_outdated.message':
    'Die gespeicherten Daten haben sich geändert.',
  'error.preview_outdated.next':
    'Prüfe die neue Vorschau und bestätige erneut.',
  'error.balance_mismatch.message': 'Die Salden stimmen nicht.',
  'error.balance_mismatch.next':
    'Exportiere die Datei neu bei der Bank und füge sie wieder hinzu.',
  'error.nothing_to_import.message': 'Die Datei enthält nichts Neues.',
  'error.nothing_to_import.next': 'Du kannst die Datei entfernen.',
  'error.invalid_decisions.message':
    'Die Entscheidungen passen nicht zur Vorschau.',
  'error.invalid_decisions.next': 'Entscheide die unklaren Umsätze erneut.',
  'error.manual_changes.message':
    'Zu diesem Import gibt es inzwischen manuelle Änderungen.',
  'error.manual_changes.next':
    'Schließe den Dialog und öffne ihn erneut, um sie zu prüfen.',
  'error.import_not_found.message': 'Diesen Import gibt es nicht mehr.',
  'error.import_not_found.next': 'Lade die Seite neu.',
  'error.request_too_large.message': 'Die Datei ist zu groß.',
  'error.request_too_large.next':
    'Exportiere einen kürzeren Zeitraum und füge die Datei hinzu.',

  'problem.not_well_formed.message': 'Die Datei ist kein gültiges XML.',
  'problem.not_well_formed.next':
    'Exportiere die Umsätze als camt.052 (XML oder ZIP) und füge die Datei hinzu.',
  'problem.dtd_not_allowed.message':
    'Die Datei enthält eine Dokumenttypdefinition, die aus Sicherheitsgründen abgelehnt wird.',
  'problem.dtd_not_allowed.next':
    'Exportiere die Datei direkt bei der Bank, ohne sie zu bearbeiten.',
  'problem.unsupported_format.message':
    'Das ist keine camt.052-Datei einer unterstützten Version.',
  'problem.unsupported_format.next':
    'Exportiere die Umsätze als camt.052 (Version 001.02 oder 001.08).',
  'problem.missing_element.message': 'In der Datei fehlt eine Pflichtangabe.',
  'problem.missing_element.next':
    'Exportiere die Datei neu. Bleibt der Fehler, melde ihn mit der Fundstelle, ohne die Datei weiterzugeben.',
  'problem.duplicate_element.message': 'Eine Angabe kommt doppelt vor.',
  'problem.duplicate_element.next':
    'Exportiere die Datei neu. Bleibt der Fehler, melde ihn mit der Fundstelle, ohne die Datei weiterzugeben.',
  'problem.unexpected_element.message':
    'Die Datei enthält eine Buchung an unerwarteter Stelle.',
  'problem.unexpected_element.next':
    'Exportiere die Datei neu. Bleibt der Fehler, melde ihn mit der Fundstelle, ohne die Datei weiterzugeben.',
  'problem.invalid_value.message': 'Die Datei enthält einen ungültigen Wert.',
  'problem.invalid_value.next':
    'Exportiere die Datei neu. Bleibt der Fehler, melde ihn mit der Fundstelle, ohne die Datei weiterzugeben.',
  'problem.unsupported_status.message':
    'Eine Buchung ist weder gebucht noch vorgemerkt.',
  'problem.unsupported_status.next':
    'Exportiere nur gebuchte und vorgemerkte Umsätze.',
  'problem.file_too_large.message': 'Die Datei ist zu groß.',
  'problem.file_too_large.next': 'Exportiere einen kürzeren Zeitraum.',
  'problem.too_complex.message': 'Die Datei ist zu umfangreich.',
  'problem.too_complex.next': 'Exportiere einen kürzeren Zeitraum.',
  'problem.damaged_archive.message': 'Das ZIP-Archiv ist beschädigt.',
  'problem.damaged_archive.next': 'Lade das Archiv neu von der Bank herunter.',
  'problem.unsupported_archive.message':
    'Das ZIP-Archiv ist anders aufgebaut als erwartet.',
  'problem.unsupported_archive.next':
    'Füge das unveränderte Archiv der Bank oder die XML-Dateien einzeln hinzu.',
  'problem.encrypted_archive.message': 'Das ZIP-Archiv ist verschlüsselt.',
  'problem.encrypted_archive.next':
    'Lade ein Archiv ohne Passwort herunter oder füge die XML-Dateien einzeln hinzu.',
  'problem.empty_archive.message': 'Das ZIP-Archiv enthält keine Dateien.',
  'problem.empty_archive.next': 'Exportiere den Zeitraum neu.',
  'problem.archive_too_large.message': 'Das ZIP-Archiv ist zu groß.',
  'problem.archive_too_large.next': 'Exportiere einen kürzeren Zeitraum.',
  'problem.too_many_files.message':
    'Das ZIP-Archiv enthält zu viele Dateien.',
  'problem.too_many_files.next': 'Exportiere einen kürzeren Zeitraum.',
} as const
