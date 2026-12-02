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
  'files.drop':
    'camt.052-Dateien (XML oder ZIP) oder CSV-Dateien hierher ziehen',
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
  'card.profile': 'CSV-Profil',
  'card.profile.automatic': 'An den Spaltennamen erkennen',
  'card.profile.unlisted': 'Nicht (mehr) gespeichertes Profil',
  'card.profile.used': 'CSV-Profil:',
  'card.profile.map': 'Spalten zuordnen',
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

  'profiles.heading': 'CSV-Profile',
  'profiles.delete': 'Löschen',
  'profiles.delete.label': 'CSV-Profil {name} löschen',
  'profiles.delete.title': 'CSV-Profil löschen?',
  'profiles.delete.effect':
    'Das Profil „{name}“ wird gelöscht. Bereits importierte Umsätze bleiben erhalten.',
  'profiles.delete.confirm': 'Profil löschen',

  'mapping.title': 'Spalten zuordnen',
  'mapping.explanation':
    'Lege fest, wie diese Datei zu lesen ist. Gespeichert werden nur die Spaltennamen und deine Angaben, keine Umsätze.',
  'mapping.loading': 'Datei wird gelesen',
  'mapping.encoding': 'Zeichensatz',
  'mapping.encoding.utf-8': 'UTF-8',
  'mapping.encoding.utf-16': 'UTF-16',
  'mapping.encoding.windows-1252': 'Windows-1252 (Westeuropa)',
  'mapping.encoding.iso-8859-15': 'ISO 8859-15 (Westeuropa)',
  'mapping.delimiter': 'Trennzeichen',
  'mapping.delimiter.semicolon': 'Semikolon ;',
  'mapping.delimiter.comma': 'Komma ,',
  'mapping.delimiter.tab': 'Tabulator',
  'mapping.delimiter.pipe': 'Senkrechter Strich |',
  'mapping.sample': 'Anfang der Datei',
  'mapping.sample.line': 'Zeile',
  'mapping.header': 'Zeile mit den Spaltennamen',
  'mapping.dates': 'Datum',
  'mapping.booking_date': 'Buchungstag',
  'mapping.value_date': 'Wertstellung',
  'mapping.dateFormat': 'Datumsformat',
  'mapping.dateFormat.DD.MM.YYYY': 'TT.MM.JJJJ',
  'mapping.dateFormat.DD.MM.YY': 'TT.MM.JJ',
  'mapping.dateFormat.YYYY-MM-DD': 'JJJJ-MM-TT',
  'mapping.dateFormat.DD/MM/YYYY': 'TT/MM/JJJJ',
  'mapping.dateFormat.MM/DD/YYYY': 'MM/TT/JJJJ',
  'mapping.amounts': 'Beträge',
  'mapping.amountKind': 'Aufbau der Beträge',
  'mapping.amountKind.signed': 'Eine Spalte mit Vorzeichen',
  'mapping.amountKind.indicator': 'Betrag und Soll/Haben-Kennzeichen',
  'mapping.amountKind.split': 'Getrennte Spalten für Aus- und Eingänge',
  'mapping.decimalSeparator': 'Dezimaltrennzeichen',
  'mapping.decimalSeparator.comma': 'Komma (1.234,56)',
  'mapping.decimalSeparator.point': 'Punkt (1,234.56)',
  'mapping.amount': 'Betrag',
  'mapping.positiveIsOutgoing': 'Positive Beträge sind Ausgaben',
  'mapping.indicator': 'Spalte mit dem Kennzeichen',
  'mapping.outgoing': 'Kennzeichen für Ausgaben',
  'mapping.incoming': 'Kennzeichen für Einnahmen',
  'mapping.debit': 'Spalte für Ausgänge',
  'mapping.credit': 'Spalte für Eingänge',
  'mapping.currencyColumn': 'Spalte mit der Währung',
  'mapping.currencyColumn.none': 'Keine: feste Währung',
  'mapping.currencyCode': 'Feste Währung',
  'mapping.details': 'Weitere Angaben (freiwillig)',
  'mapping.counterparty_name': 'Gegenpartei',
  'mapping.counterparty_iban': 'IBAN der Gegenpartei',
  'mapping.end_to_end_reference': 'Ende-zu-Ende-Referenz',
  'mapping.mandate_reference': 'Mandatsreferenz',
  'mapping.creditor_id': 'Gläubiger-ID',
  'mapping.bank_reference': 'Eindeutige Referenz der Bank',
  'mapping.account_iban': 'IBAN des eigenen Kontos',
  'mapping.purpose': 'Verwendungszweck (eine oder mehrere Spalten)',
  'mapping.status': 'Vorgemerkte Umsätze',
  'mapping.statusColumn': 'Spalte für den Status',
  'mapping.statusColumn.none': 'Keine: alles ist gebucht',
  'mapping.booked': 'Wert für gebucht (darf leer sein)',
  'mapping.pending': 'Wert für vorgemerkt',
  'mapping.name': 'Name des Profils',
  'mapping.incomplete':
    'Zum Speichern fehlen noch der Buchungstag oder die Angaben zu den Beträgen, oder zwei Angaben widersprechen sich.',
  'mapping.save': 'Profil speichern',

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
    'Exportiere die Umsätze als camt.052 (XML oder ZIP) oder als CSV-Datei mit der Endung „.csv“.',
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
    'Prüfe bei CSV-Dateien die Spaltenzuordnung, sonst exportiere die Datei neu.',
  'problem.duplicate_element.message': 'Eine Angabe kommt doppelt vor.',
  'problem.duplicate_element.next':
    'Exportiere die Datei neu. Bleibt der Fehler, melde ihn mit der Fundstelle, ohne die Datei weiterzugeben.',
  'problem.unexpected_element.message':
    'Die Datei enthält eine Buchung an unerwarteter Stelle.',
  'problem.unexpected_element.next':
    'Exportiere die Datei neu. Bleibt der Fehler, melde ihn mit der Fundstelle, ohne die Datei weiterzugeben.',
  'problem.invalid_value.message': 'Die Datei enthält einen ungültigen Wert.',
  'problem.invalid_value.next':
    'Prüfe bei CSV-Dateien die Spaltenzuordnung, sonst exportiere die Datei neu.',
  'problem.unsupported_status.message':
    'Eine Buchung ist weder gebucht noch vorgemerkt.',
  'problem.unsupported_status.next':
    'Exportiere nur gebuchte und vorgemerkte Umsätze oder prüfe bei CSV-Dateien die Werte für den Status.',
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
  'problem.too_many_files.message': 'Das ZIP-Archiv enthält zu viele Dateien.',
  'problem.too_many_files.next': 'Exportiere einen kürzeren Zeitraum.',
  'problem.empty_file.message': 'Die Datei ist leer.',
  'problem.empty_file.next':
    'Exportiere sie neu bei der Bank und füge sie wieder hinzu.',
  'problem.invalid_encoding.message':
    'Die Datei hat einen anderen Zeichensatz als angegeben.',
  'problem.invalid_encoding.next':
    'Wähle beim Zuordnen der Spalten einen anderen Zeichensatz oder exportiere die Datei neu.',
  'problem.invalid_csv.message':
    'Eine Zeile ist keine gültige CSV-Zeile, etwa wegen eines offenen Anführungszeichens.',
  'problem.invalid_csv.next':
    'Prüfe das Trennzeichen oder exportiere die Datei neu.',
  'problem.header_not_found.message':
    'Die Spaltennamen des Profils kommen in der Datei nicht vor.',
  'problem.header_not_found.next':
    'Wähle ein anderes Profil oder ordne die Spalten neu zu.',
  'problem.ambiguous_header.message':
    'Die Spaltennamen sind nicht eindeutig: Ein Name oder die ganze Kopfzeile kommt doppelt vor.',
  'problem.ambiguous_header.next':
    'Ordne eine eindeutig benannte Spalte zu oder exportiere nur einen Zeitraum pro Datei.',
  'problem.column_count.message':
    'Eine Zeile hat eine andere Zahl von Spalten als die Kopfzeile.',
  'problem.column_count.next':
    'Exportiere die Datei neu, ohne sie zu bearbeiten. Summenzeilen am Ende werden nicht unterstützt.',
  'problem.invalid_date.message':
    'Ein Datum passt nicht eindeutig zum Datumsformat.',
  'problem.invalid_date.next':
    'Prüfe beim Zuordnen der Spalten das Datumsformat und die Spalte.',
  'problem.invalid_amount.message':
    'Ein Betrag lässt sich nicht eindeutig lesen.',
  'problem.invalid_amount.next':
    'Prüfe beim Zuordnen der Spalten das Dezimaltrennzeichen und die Spalte.',
  'problem.ambiguous_amount.message':
    'Bei einem Betrag ist nicht eindeutig, ob er Ausgabe oder Einnahme ist.',
  'problem.ambiguous_amount.next':
    'Prüfe beim Zuordnen der Spalten den Aufbau der Beträge.',
  'error.profile_required.message':
    'Zu den Spaltennamen dieser Datei gibt es noch kein Profil.',
  'error.profile_required.next': 'Ordne die Spalten zu.',
  'error.several_profiles.message': 'Mehrere Profile passen zu dieser Datei.',
  'error.several_profiles.next': 'Wähle das richtige Profil.',
  'error.profile_not_found.message': 'Dieses Profil gibt es nicht mehr.',
  'error.profile_not_found.next': 'Wähle ein anderes Profil.',

  'nav.label': 'Bereiche',
  'nav.transactions': 'Umsätze',
  'nav.import': 'Import',

  'tx.heading': 'Umsätze',
  'tx.filters': 'Suche und Filter',
  'tx.filter.text': 'Suche',
  'tx.filter.text.hint': 'Name, Zweck, IBAN, Referenz oder Notiz',
  'tx.filter.account': 'Konto',
  'tx.filter.account.all': 'Alle Konten',
  'tx.filter.from': 'Gebucht ab',
  'tx.filter.to': 'Gebucht bis',
  'tx.filter.status': 'Status',
  'tx.filter.status.all': 'Alle',
  'tx.filter.direction': 'Art',
  'tx.filter.direction.all': 'Einnahmen und Ausgaben',
  'tx.filter.direction.income': 'Nur Einnahmen',
  'tx.filter.direction.expense': 'Nur Ausgaben',
  'tx.filter.currency': 'Währung',
  'tx.filter.currency.hint': 'Zum Beispiel EUR',
  'tx.filter.min': 'Betrag ab',
  'tx.filter.max': 'Betrag bis',
  'tx.filter.amount.invalid': 'Zahl wie 12,50 eingeben.',
  'tx.filter.currency.invalid': 'Für Beträge eine Währung wie EUR angeben.',
  'tx.filter.period.invalid': '„Gebucht bis“ liegt vor „Gebucht ab“.',
  'tx.filter.amount.range': '„Betrag bis“ ist kleiner als „Betrag ab“.',
  'tx.filter.apply': 'Anwenden',
  'tx.filter.reset': 'Zurücksetzen',
  'tx.status.booked': 'Gebucht',
  'tx.status.pending': 'Vorgemerkt',

  'tx.loading': 'Umsätze werden geladen …',
  'tx.failed': 'Umsätze konnten nicht geladen werden',
  'tx.empty': 'Keine Umsätze gefunden.',
  'tx.empty.filtered': 'Keine Umsätze für diese Suche und Filter.',
  'tx.summary': '{count} Umsätze gefunden',
  'tx.table': 'Umsätze',
  'tx.column.status': 'Status',
  'tx.column.details': 'Details',
  'tx.pending.date': 'noch ohne Buchungsdatum',
  'tx.note.marker': 'Mit Notiz',
  'tx.details': 'Details zu {name}',
  'tx.details.unnamed': 'Umsatz',
  'tx.page': 'Seite {page} von {pages}',
  'tx.page.previous': 'Zurück',
  'tx.page.next': 'Weiter',

  'tx.totals.heading': 'Summen der gefundenen Umsätze',
  'tx.totals.currency': 'Währung',
  'tx.totals.income': 'Einnahmen',
  'tx.totals.expense': 'Ausgaben',
  'tx.totals.count': 'Gebuchte Umsätze',
  'tx.totals.pending':
    'Vorgemerkte Umsätze unter den Treffern: {count}. Sie zählen nicht zu den Summen.',
  'tx.totals.none': 'Keine gebuchten Umsätze, daher keine Summen.',

  'detail.title': 'Umsatz',
  'detail.loading': 'Details werden geladen …',
  'detail.failed': 'Details konnten nicht geladen werden',
  'detail.close': 'Schließen',
  'detail.account': 'Konto',
  'detail.amount': 'Betrag',
  'detail.status': 'Status',
  'detail.booking': 'Buchungsdatum',
  'detail.value': 'Wertstellung',
  'detail.counterparty': 'Gegenpartei',
  'detail.iban': 'IBAN der Gegenpartei',
  'detail.purpose': 'Verwendungszweck',
  'detail.reversal': 'Rückbuchung',
  'detail.reversal.yes': 'Die Bank kennzeichnet den Umsatz als Rückbuchung.',
  'detail.end_to_end': 'Ende-zu-Ende-Referenz',
  'detail.mandate': 'Mandatsreferenz',
  'detail.creditor': 'Gläubiger-ID',
  'detail.bank_reference': 'Bankreferenz',
  'detail.origin': 'Herkunft',
  'detail.origin.value': '{file} ({format}), importiert am {date}',
  'detail.none': '–',
  'note.label': 'Notiz',
  'note.hint': 'Nur für dich. Bleibt bei weiteren Importen erhalten.',
  'note.save': 'Notiz speichern',
  'note.saving': 'Wird gespeichert …',
  'note.saved': 'Notiz gespeichert.',
  'note.failed': 'Notiz konnte nicht gespeichert werden',

  'error.transaction_not_found.message': 'Diesen Umsatz gibt es nicht mehr.',
  'error.transaction_not_found.next': 'Aktualisiere die Liste.',
} as const
