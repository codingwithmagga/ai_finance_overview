/** German UI text. Placeholders such as {count} are filled in by `t`. */
export const de = {
  'app.title': 'Finanzübersicht',
  'start.heading': 'Import',
  'start.description':
    'Kontoauszüge hinzufügen, Vorschau prüfen, Import bestätigen. Deine Daten bleiben auf diesem Rechner.',
  'area.loading': 'Bereich wird geladen …',
  'area.failed':
    'Dieser Bereich konnte nicht geladen werden. Lade die Seite neu, zum Beispiel nach einem Update der Anwendung.',
  'health.checking': 'Verbindung wird geprüft …',
  'health.ready': 'Die Anwendung ist bereit.',
  'health.unreachable': 'Der lokale Server ist nicht erreichbar.',

  'files.label': 'Kontoauszugsdateien',
  'files.drop':
    'camt.052-Dateien (XML oder ZIP), CSV- oder Excel-Dateien (.xlsx) hierher ziehen',
  'files.choose': 'Dateien auswählen',
  'files.heading': 'Ausgewählte Dateien',

  'card.reading': 'Vorschau wird erstellt …',
  'card.account': 'Konto',
  'card.account.detected': 'Konto (an der IBAN erkannt):',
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
  'card.month': 'Monat der Datei',
  'card.month.none': 'Nicht angeben',
  'card.month.help':
    'Wähle ihn, wenn die Datei alle Umsätze eines Monats enthält. Dann gelten auch Tage ohne Buchung als abgedeckt, im laufenden Monat bis gestern. Sonst zählt nur die Zeit von der ersten bis zur letzten Buchung.',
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
  'mapping.sheet': 'Tabellenblatt',
  'mapping.purchase_date': 'Kaufdatum',
  'mapping.originalAmount': 'Ursprünglicher Betrag (Kreditkarte, freiwillig)',
  'mapping.originalCurrency': 'Währung des ursprünglichen Betrags',
  'mapping.account_iban': 'IBAN des eigenen Kontos',
  'mapping.purpose': 'Verwendungszweck (eine oder mehrere Spalten)',
  'mapping.status': 'Vorgemerkte Umsätze',
  'mapping.statusColumn': 'Spalte für den Status',
  'mapping.statusColumn.none': 'Keine: alles ist gebucht',
  'mapping.booked': 'Wert für gebucht (darf leer sein)',
  'mapping.pending': 'Wert für vorgemerkt',
  'mapping.pendingInBookingDate':
    'Steht im Buchungstag kein Datum, sondern dieser Wert, ist der Umsatz vorgemerkt.',
  'mapping.endsAtBlankRow':
    'Tabelle endet an der ersten leeren Zeile (darunter folgen andere Tabellen)',
  'mapping.name': 'Name des Profils',
  'mapping.incomplete':
    'Zum Speichern fehlen noch der Buchungstag oder die Angaben zu den Beträgen, oder zwei Angaben widersprechen sich.',
  'mapping.save': 'Profil speichern',

  'column.date': 'Datum',
  'column.counterparty': 'Gegenpartei',
  'column.purpose': 'Verwendungszweck',
  'column.amount': 'Betrag',
  'tx.original': 'ursprünglich {amount}',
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
  'accounts.type.savings': 'Tagesgeldkonto',
  'accounts.type.credit_card': 'Kreditkarte',
  'accounts.type.settlement': 'Verrechnungskonto',
  'accounts.type.securities': 'Depot',
  'accounts.type.building_savings': 'Bausparvertrag',
  'accounts.never': 'Noch nie importiert',
  'accounts.unknown': 'Unbekanntes Konto',
  'accounts.gap':
    '{account}: Für {periods} wurde nichts importiert. Exportiere diesen Zeitraum bei der Bank und importiere die Datei.',
  'accounts.gap.empty.explain':
    'Wurde in einem Zeitraum nichts gebucht, etwa an Feiertagen, bestätige das:',
  'accounts.gap.empty': 'Keine Buchungen {period}',
  'accounts.gap.emptyFailed':
    'Der Zeitraum konnte nicht als leer bestätigt werden',
  'accounts.current.button': 'Aktuell bis …',
  'accounts.current.button.label': 'Angeben, bis wann {account} aktuell ist',
  'accounts.current.title': '{account}: Bis wann aktuell?',
  'accounts.current.explain':
    'Die Importe reichen bis zum {day}. Gab es danach keine weiteren Buchungen, gib den letzten Tag an, bis zu dem die Daten vollständig sind.',
  'accounts.current.day': 'Aktuell bis einschließlich',
  'accounts.current.save': 'Speichern',
  'accounts.current.failed': 'Der Tag konnte nicht gespeichert werden',
  'accounts.empty.confirmed': 'Ohne Buchungen bestätigt: {period}',
  'accounts.empty.withdraw': 'Zurücknehmen',
  'accounts.empty.withdraw.label':
    'Bestätigung ohne Buchungen für {period} zurücknehmen',
  'accounts.empty.withdrawFailed':
    'Die Bestätigung konnte nicht zurückgenommen werden',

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
  'undo.unlinked':
    'Diese Verträge verlieren ihre Zahlungen, weil von deren Reihe nichts übrig bleibt:',
  'undo.documents':
    'Diese Zahlungsreihen verschwinden, und mit ihnen ihre verknüpften Dokumente:',
  'undo.documents.item': '{name} (verknüpfte Dokumente: {count})',
  'undo.confirm': 'Import rückgängig machen',
  'undo.cancel': 'Abbrechen',

  'dialog.cancel': 'Abbrechen',
  'section.title': '{title} ({count})',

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
  'error.account_required.next': 'Wähle ein Konto.',
  'error.account_mismatch.message':
    'Die Datei passt nicht zu diesem Konto: Sie gehört zu einem anderen Konto.',
  'error.account_mismatch.next': 'Wähle das passende Konto.',
  'error.account_type_mismatch.message':
    'Diese Datei ist ein Depot-Export und passt nur zu einem Depotkonto.',
  'error.account_type_mismatch.next': 'Wähle ein Konto der Art Depot.',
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
  'error.invalid_month.message':
    'Die Datei enthält nichts aus dem gewählten Monat.',
  'error.invalid_month.next': 'Wähle einen anderen Monat.',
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
    'Exportiere die Umsätze als camt.052 (XML oder ZIP) oder als CSV-Datei mit der Endung „.csv“ oder als Excel-Datei mit der Endung „.xlsx“.',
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
  'problem.invalid_spreadsheet.message':
    'Die Tabelle ist beschädigt oder enthält eine Zelle, die sich nicht lesen lässt.',
  'problem.invalid_spreadsheet.next':
    'Exportiere die Datei als .xlsx neu und speichere sie nicht in einem anderen Programm.',
  'problem.sheet_not_found.message':
    'Das Tabellenblatt des Profils kommt in der Datei nicht vor.',
  'problem.sheet_not_found.next':
    'Wähle ein anderes Profil oder ordne die Spalten neu zu.',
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
  'problem.unknown_transaction_type.message':
    'Die Datei enthält eine Art von Buchung, die das Profil nicht kennt.',
  'problem.unknown_transaction_type.next':
    'Nichts wurde importiert. Melde die Art der Buchung, damit das Profil sie lernt; sie wird nie übersprungen.',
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
  'nav.open': 'Navigation öffnen',
  'nav.group.money': 'Geldbewegungen',
  'nav.group.commitments': 'Verpflichtungen',
  'nav.group.assets': 'Vermögen',
  'nav.group.admin': 'Verwaltung',
  'nav.transactions': 'Umsätze',
  'nav.import': 'Import',
  'nav.accounts': 'Konten',
  'accountsPage.heading': 'Konten',
  'accountsPage.description':
    'Hier legst du Konten an, benennst sie um, änderst ihre Art oder löschst sie mit allem, was zu ihnen importiert wurde.',
  'accountsPage.failed': 'Die Konten konnten nicht geladen werden',
  'accountsPage.loading': 'Konten werden geladen',
  'accountsPage.column.imports': 'Importe',
  'accountsPage.column.transactions': 'Umsätze',
  'accountsPage.column.actions': 'Aktionen',
  'accountsPage.edit': 'Bearbeiten',
  'accountsPage.edit.label': '{account} bearbeiten',
  'accountsPage.edit.title': 'Konto bearbeiten',
  'accountsPage.edit.save': 'Speichern',
  'accountsPage.edit.failed': 'Das Konto konnte nicht geändert werden',
  'accountsPage.edit.locked':
    'Kreditkarte und Depot speichern eigene Angaben. Zu ihnen oder von ihnen weg geht es nur, solange das Konto keine Umsätze hat.',
  'accountsPage.edit.terms':
    'Die gespeicherten Vertragsdaten des Bausparvertrags werden dabei entfernt.',
  'accountsPage.delete': 'Löschen',
  'accountsPage.delete.label': '{account} löschen',
  'accountsPage.delete.title': '{account} löschen?',
  'accountsPage.delete.loading': 'Folgen werden ermittelt',
  'accountsPage.delete.failed': 'Das Konto konnte nicht gelöscht werden',
  'accountsPage.delete.effect': 'Mit dem Konto wird gelöscht:',
  'accountsPage.delete.imports': 'Importe: {count}',
  'accountsPage.delete.transactions': 'Umsätze: {count}',
  'accountsPage.delete.manual': 'Davon von Hand geändert: {count}',
  'accountsPage.delete.transfers':
    'Umbuchungen, die ihre Gegenseite verlieren: {count}',
  'accountsPage.delete.series': 'Serien, die Zahlungen verlieren: {count}',
  'accountsPage.delete.documents': 'Verknüpfte Dokumente: {count}',
  'accountsPage.delete.terms': 'Die Vertragsdaten des Bausparvertrags',
  'accountsPage.delete.final':
    'Das lässt sich nicht rückgängig machen. Die Dateien kannst du später in ein neues Konto importieren.',
  'accountsPage.delete.understood':
    'Ich habe verstanden, dass das Löschen endgültig ist',
  'accountsPage.delete.confirm': 'Endgültig löschen',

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
  'page.navigation': 'Seitennavigation',
  'page.first': 'Erste Seite',
  'page.last': 'Letzte Seite',
  'page.previous': 'Vorherige Seite',
  'page.next': 'Nächste Seite',
  'page.number': 'Seite {page}',
  'page.jump': 'Gehe zu Seite',
  'page.jump.go': 'Los',
  'page.jump.invalid': 'Wähle eine Seite von 1 bis {pages}.',
  'page.size': 'Einträge pro Seite',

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
  'detail.original': 'Ursprünglicher Betrag',
  'detail.purchase': 'Kaufdatum',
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

  'nav.inbox': 'Posteingang',
  'nav.categories': 'Kategorien',

  'category.unknown': 'Unbekannte Kategorie',
  'category.none': 'Ohne Kategorie',
  'category.choose': 'Kategorie wählen',
  'category.top': 'Oberkategorie',
  'category.top.none': 'Keine (oberste Ebene)',
  'category.name': 'Name',
  'category.parent': 'Gehört zu',
  'category.add': 'Kategorie hinzufügen',
  'category.rename': 'Bearbeiten',
  'category.rename.label': 'Kategorie {name} bearbeiten',
  'category.rename.title': 'Kategorie bearbeiten',
  'category.save': 'Speichern',
  'category.cancel': 'Abbrechen',
  'category.delete': 'Löschen',
  'category.delete.label': 'Kategorie {name} löschen',
  'category.delete.title': 'Kategorie löschen',
  'category.delete.explain':
    'Alle Umsätze und Regeln dieser Kategorie{children} wechseln zur gewählten Ersatzkategorie. Das lässt sich nicht rückgängig machen.',
  'category.delete.children': ' und ihrer Unterkategorien',
  'category.delete.replacement': 'Ersatzkategorie',
  'category.delete.confirm': 'Endgültig löschen',
  'category.delete.done':
    'Gelöscht. Verschobene Umsätze: {transactions}, Regeln: {rules}.',
  'category.move': 'Verschieben',
  'category.move.label': 'Kategorie {name} verschieben',
  'category.move.title': '{name} verschieben',
  'category.move.hint':
    'Zum Verschieben eine Kategorie auf eine andere ziehen oder „Verschieben“ wählen. Auf jeder Ebene ist alphabetisch sortiert.',
  'category.move.place': 'Neuer Platz',
  'category.move.choose': 'Platz wählen',
  'category.move.top': 'Oberste Ebene',
  'category.move.below': 'Unter {name}',
  'category.move.explain': 'Umsätze, Regeln und Verträge bleiben zugeordnet.',
  'category.move.children':
    'Diese Unterkategorien ziehen mit um und stehen danach neben {name} unter {parent}: {names}',
  'category.move.proof':
    'Umsätze in diesen Kategorien brauchen danach keinen Beleg mehr: {names}',
  'category.move.done': '{name} ist verschoben.',
  'category.move.failed': 'Kategorie konnte nicht verschoben werden',
  'category.merge': 'Zusammenführen',
  'category.merge.label': 'Kategorie {name} zusammenführen',
  'category.merge.title': '{name} zusammenführen',
  'category.merge.explain':
    '{name} geht in der gewählten Zielkategorie auf. Die Zielkategorie behält ihren Namen, ihren Platz und die Einstellung „Braucht Beleg“.',
  'category.merge.target': 'Zielkategorie',
  'category.merge.loading': 'Folgen werden ermittelt',
  'category.merge.effect': 'Das wechselt zur Zielkategorie:',
  'category.merge.transactions': 'Umsätze: {count}',
  'category.merge.manual': 'Davon von Hand zugeordnet: {count}',
  'category.merge.rules': 'Regeln: {count}',
  'category.merge.contracts': 'Verträge: {count}',
  'category.merge.moved':
    'Unterkategorien, die unter die Zielkategorie wandern: {names}',
  'category.merge.joined':
    'Unterkategorien, die in der gleichnamigen Unterkategorie der Zielkategorie aufgehen: {names}',
  'category.merge.proof':
    'Die Zielkategorie braucht keinen Beleg. Umsätze, die bisher einen Beleg brauchten, brauchen danach keinen Beleg mehr.',
  'category.merge.final':
    'Von Hand zugeordnete Umsätze bleiben von Hand zugeordnet, Regeln behalten ihre Reihenfolge. {name} wird danach gelöscht; das lässt sich nicht rückgängig machen.',
  'category.merge.understood': 'Ich habe verstanden, was sich ändert.',
  'category.merge.confirm': 'Zusammenführen',
  'category.merge.done':
    'Zusammengeführt. Verschobene Umsätze: {transactions}, Regeln: {rules}.',
  'category.merge.failed': 'Kategorien konnten nicht zusammengeführt werden',
  'category.counts': '{transactions} Umsätze, {rules} Regeln',
  'category.page': 'Kategorien und Regeln',
  'category.heading': 'Kategorien',
  'category.list': 'Kategorien und Unterkategorien',
  'category.failed': 'Kategorien konnten nicht geladen werden',
  'category.change.failed': 'Kategorie konnte nicht gespeichert werden',
  'category.delete.failed': 'Kategorie konnte nicht gelöscht werden',

  'rules.heading': 'Regeln',
  'rules.explain':
    'Die erste passende, aktive Regel von oben bestimmt die Kategorie. Eigene Zuordnungen haben immer Vorrang und bleiben bei Änderungen der Regeln erhalten.',
  'rules.table': 'Regeln in der Reihenfolge ihrer Anwendung',
  'rules.empty': 'Noch keine Regeln.',
  'rules.failed': 'Regeln konnten nicht geladen werden',
  'rules.change.failed': 'Regel konnte nicht geändert werden',
  'rules.add': 'Regel hinzufügen',
  'rules.column.when': 'Wenn',
  'rules.column.category': 'Kategorie',
  'rules.column.active': 'Aktiv',
  'rules.column.actions': 'Aktionen',
  'rules.enabled': 'Regel {number} ist aktiv',
  'rules.up': 'Nach oben',
  'rules.up.label': 'Regel {number} nach oben',
  'rules.down': 'Nach unten',
  'rules.down.label': 'Regel {number} nach unten',
  'rules.edit': 'Bearbeiten',
  'rules.edit.label': 'Regel {number} bearbeiten',
  'rules.delete': 'Löschen',
  'rules.delete.label': 'Regel {number} löschen',
  'rules.delete.confirm':
    'Regel {number} löschen? Umsätze, die sie kategorisiert hat, werden neu zugeordnet.',
  'rules.delete.yes': 'Löschen',

  'rule.title.new': 'Neue Regel',
  'rule.title.edit': 'Regel bearbeiten',
  'rule.category': 'Kategorie',
  'rule.enabled': 'Regel ist aktiv',
  'rule.conditions': 'Bedingungen (alle müssen zutreffen)',
  'rule.condition.add': 'Bedingung hinzufügen',
  'rule.condition.remove': 'Bedingung {number} entfernen',
  'rule.condition.group': 'Bedingung {number}',
  'rule.condition.kind': 'Bedingung {number}: Feld',
  'rule.condition.operator': 'Bedingung {number}: Vergleich',
  'rule.condition.value': 'Bedingung {number}: Text',
  'rule.condition.currency': 'Bedingung {number}: Währung',
  'rule.condition.min': 'Bedingung {number}: Betrag ab',
  'rule.condition.max': 'Bedingung {number}: Betrag bis',
  'rule.condition.direction': 'Bedingung {number}: Art',
  'rule.condition.account': 'Bedingung {number}: Konto',
  'rule.condition.account.choose': 'Konto wählen',
  'rule.kind.counterparty': 'Gegenpartei',
  'rule.kind.purpose': 'Verwendungszweck',
  'rule.kind.iban': 'IBAN der Gegenpartei',
  'rule.kind.creditor_id': 'Gläubiger-ID',
  'rule.kind.amount': 'Betrag (ohne Vorzeichen)',
  'rule.kind.direction': 'Einnahme oder Ausgabe',
  'rule.kind.account': 'Konto',
  'rule.operator.contains': 'enthält',
  'rule.operator.equals': 'ist genau',
  'rule.operator.starts_with': 'beginnt mit',
  'rule.direction.income': 'Einnahme',
  'rule.direction.expense': 'Ausgabe',
  'rule.hint.text':
    'Groß- und Kleinschreibung zählt nicht. Umlaute bleiben eigene Buchstaben: „ü“ ist nicht „ue“.',
  'rule.incomplete': 'Fülle alle Bedingungen aus, um die Vorschau zu sehen.',
  'rule.save': 'Regel speichern',
  'rule.saving': 'Wird gespeichert …',
  'rule.cancel': 'Abbrechen',
  'rule.save.failed': 'Regel konnte nicht gespeichert werden',
  'rule.preview.heading': 'Vorschau',
  'rule.preview.loading': 'Vorschau wird berechnet …',
  'rule.preview.failed': 'Vorschau konnte nicht berechnet werden',
  'rule.preview.summary':
    'Passende Umsätze: {matching}, davon von dir zugeordnet (bleiben unverändert): {manual}. Automatische Zuordnungen, die sich ändern: {changed}.',
  'rule.preview.none': 'Keine automatische Zuordnung würde sich ändern.',
  'rule.preview.table': 'Umsätze, deren Kategorie sich ändert',
  'rule.preview.shown': 'Angezeigt werden die neuesten {count}.',
  'rule.preview.before': 'Bisher',
  'rule.preview.after': 'Danach',

  'rule.describe.and': ' und ',
  'rule.describe.counterparty.contains': 'Gegenpartei enthält „{value}“',
  'rule.describe.counterparty.equals': 'Gegenpartei ist genau „{value}“',
  'rule.describe.counterparty.starts_with': 'Gegenpartei beginnt mit „{value}“',
  'rule.describe.purpose.contains': 'Zweck enthält „{value}“',
  'rule.describe.purpose.equals': 'Zweck ist genau „{value}“',
  'rule.describe.purpose.starts_with': 'Zweck beginnt mit „{value}“',
  'rule.describe.iban.contains': 'IBAN enthält „{value}“',
  'rule.describe.iban.equals': 'IBAN ist genau „{value}“',
  'rule.describe.iban.starts_with': 'IBAN beginnt mit „{value}“',
  'rule.describe.creditor_id.contains': 'Gläubiger-ID enthält „{value}“',
  'rule.describe.creditor_id.equals': 'Gläubiger-ID ist genau „{value}“',
  'rule.describe.creditor_id.starts_with': 'Gläubiger-ID beginnt mit „{value}“',
  'rule.describe.amount': 'Betrag in {currency}: {bounds}',
  'rule.describe.min': 'ab {value}',
  'rule.describe.max': 'bis {value}',
  'rule.describe.direction.income': 'Einnahme',
  'rule.describe.direction.expense': 'Ausgabe',
  'rule.describe.account': 'Konto {name}',

  'tx.column.category': 'Kategorie',
  'tx.category.quick': 'Kategorie für {name}',
  'tx.category.automatic': 'Automatisch: {category}',
  'tx.category.automatic.none': 'Automatisch (ohne Kategorie)',
  'tx.rule.offer':
    'Sollen alle Umsätze von „{name}“ künftig automatisch {category} bekommen? Speichere dafür eine Regel.',
  'tx.rule.offer.create': 'Regel erstellen',
  'tx.column.select': 'Auswahl',
  'tx.select': 'Umsatz {name} auswählen',
  'tx.select.page': 'Alle Umsätze dieser Seite auswählen',
  'tx.uncategorized': 'Ohne Kategorie',
  'tx.filter.category': 'Kategorie',
  'tx.filter.category.all': 'Alle',
  'tx.filter.category.none': 'Ohne Kategorie',
  'tx.bulk.selected': '{count} ausgewählt',
  'tx.bulk.category': 'Kategorie für die Auswahl',
  'tx.bulk.apply': 'Zuordnen',
  'tx.bulk.automatic': 'Wieder automatisch',
  'tx.bulk.done': 'Zugeordnet: {count}',
  'tx.bulk.failed': 'Zuordnung fehlgeschlagen',
  'inbox.heading': 'Posteingang',
  'inbox.description':
    'Umsätze ohne Kategorie. Ordne sie zu oder lege eine Regel an.',
  'inbox.empty': 'Alles ist kategorisiert.',

  'detail.category': 'Kategorie',
  'detail.category.manual': 'Von dir zugeordnet.',
  'detail.category.rule': 'Automatisch durch Regel: {rule}',
  'detail.category.rule.unknown': 'Automatisch durch eine Regel.',
  'detail.category.contract': 'Automatisch durch den Vertrag: {contract}',
  'detail.category.contract.unknown': 'Automatisch durch einen Vertrag.',
  'detail.category.none':
    'Keine Kategorie: Keine aktive Regel passt, und du hast nichts zugeordnet.',
  'detail.category.set': 'Kategorie festlegen',
  'detail.category.automatic': 'Automatisch (Vertrag oder Regeln)',
  'detail.category.failed': 'Kategorie konnte nicht gespeichert werden',
  'detail.category.rule.create': 'Regel aus diesem Umsatz erstellen',

  'error.category_not_found.message': 'Diese Kategorie gibt es nicht mehr.',
  'error.category_not_found.next': 'Aktualisiere die Seite.',
  'error.category_name_taken.message':
    'Auf dieser Ebene gibt es schon eine Kategorie mit diesem Namen.',
  'error.category_name_taken.next': 'Wähle einen anderen Namen.',
  'error.category_too_deep.message':
    'Es gibt nur zwei Ebenen: Oberkategorien und ihre Unterkategorien.',
  'error.category_too_deep.next':
    'Wähle eine Oberkategorie, die selbst keine Unterkategorie ist.',
  'error.invalid_replacement.message':
    'Diese Ersatzkategorie ist nicht möglich.',
  'error.invalid_replacement.next':
    'Wähle eine andere Kategorie, die nicht mit gelöscht wird.',
  'error.invalid_merge_target.message':
    'Diese Zielkategorie ist nicht möglich.',
  'error.invalid_merge_target.next':
    'Wähle eine andere Kategorie, die nicht die Kategorie selbst oder eine ihrer Unterkategorien ist.',
  'error.category_changed.message':
    'Die Kategorien haben sich geändert, seit die Folgen angezeigt wurden.',
  'error.category_changed.next':
    'Prüfe die neuen Folgen und bestätige noch einmal.',
  'error.rule_not_found.message': 'Diese Regel gibt es nicht mehr.',
  'error.rule_not_found.next': 'Aktualisiere die Seite.',
  'error.invalid_order.message':
    'Die Reihenfolge der Regeln hat sich geändert.',
  'error.invalid_order.next': 'Aktualisiere die Seite und versuche es erneut.',
  'error.too_many_rules.message':
    'Es gibt schon die größte erlaubte Zahl an Regeln.',
  'error.too_many_rules.next': 'Lösche nicht mehr benötigte Regeln.',
  'error.transfer_not_found.message': 'Diese Umbuchung gibt es nicht mehr.',
  'error.transfer_not_found.next': 'Aktualisiere die Seite.',
  'error.already_linked.message':
    'Einer der Umsätze ist schon Teil einer Umbuchung.',
  'error.already_linked.next':
    'Löse zuerst die bestehende Verknüpfung oder aktualisiere die Seite.',
  'error.invalid_transfer.message':
    'Diese Umsätze passen nicht als Umbuchung zusammen.',
  'error.invalid_transfer.next':
    'Eine Umbuchung braucht zwei gebuchte Umsätze in verschiedenen Konten mit gleichem Betrag, entgegengesetztem Vorzeichen und gleicher Währung.',

  'error.series_not_found.message': 'Diese Zahlungsreihe gibt es nicht mehr.',
  'error.series_not_found.next': 'Aktualisiere die Seite.',
  'error.already_in_series.message':
    'Einer der Umsätze gehört schon zu einer Entscheidung.',
  'error.already_in_series.next': 'Aktualisiere die Seite.',
  'error.invalid_series.message':
    'Diese Umsätze passen nicht als wiederkehrende Zahlung zusammen.',
  'error.invalid_series.next':
    'Eine Reihe braucht mindestens zwei gebuchte Ausgaben in einer Währung, die in einem regelmäßigen Abstand liegen. Zusammenführen geht nur für verschiedene bestätigte Reihen derselben Währung.',
  'error.not_confirmed.message':
    'Nur bestätigte Reihen lassen sich beenden oder zusammenführen.',
  'error.not_confirmed.next': 'Aktualisiere die Seite.',

  'nav.transfers': 'Umbuchungen',
  'transfer.mark': 'Umbuchung',
  'transfer.mark.single': 'Umbuchung (Gegenkonto fehlt)',
  'tx.filter.transfer': 'Umbuchungen',
  'tx.filter.transfer.all': 'Mit und ohne',
  'tx.filter.transfer.only': 'Nur Umbuchungen',
  'tx.filter.transfer.none': 'Ohne Umbuchungen',
  'tx.totals.transfers':
    '{count} Umbuchungen zwischen eigenen Konten sind nicht eingerechnet.',
  'tx.bulk.link': 'Als Umbuchung verknüpfen',
  'tx.bulk.link.failed': 'Verknüpfung fehlgeschlagen',
  'tx.bulk.linked': 'Umbuchung verknüpft.',
  'detail.transfer': 'Umbuchung',
  'detail.transfer.none':
    'Keine Umbuchung. Der Umsatz zählt als Einnahme oder Ausgabe.',
  'detail.transfer.paired':
    'Umbuchung zwischen eigenen Konten, weder Einnahme noch Ausgabe.',
  'detail.transfer.single':
    'Umbuchung, deren Gegenbuchung nicht importiert ist. Sie zählt weder als Einnahme noch als Ausgabe.',
  'detail.transfer.source.auto': 'Von der App gefunden.',
  'detail.transfer.source.manual': 'Von dir festgelegt.',
  'detail.transfer.partner': 'Gegenbuchung',
  'detail.transfer.partner.value': '{account}, {date}, {amount}',
  'detail.transfer.mark':
    'Als Umbuchung markieren (Gegenkonto nicht importiert)',
  'detail.transfer.unlink': 'Verknüpfung lösen',
  'detail.transfer.failed': 'Umbuchung konnte nicht geändert werden',
  'transfers.heading': 'Umbuchungen',
  'transfers.description':
    'Überweisungen zwischen deinen eigenen Konten sind weder Einnahme noch Ausgabe. Die App verknüpft eindeutige Paare selbst; bei allen anderen entscheidest du.',
  'transfers.loading': 'Umbuchungen werden gesucht …',
  'transfers.failed': 'Umbuchungen konnten nicht geladen werden',
  'transfers.linked': '{count} eindeutige Paare wurden verknüpft.',
  'transfers.search': 'Erneut suchen',
  'transfers.suggestions': 'Vorschläge',
  'transfers.suggestions.none':
    'Keine Vorschläge, über die du entscheiden musst.',
  'transfers.suggestions.table': 'Vorgeschlagene Umbuchungen',
  'transfers.certainty.ambiguous':
    'Mehrere Umsätze kommen in Frage. Wähle das richtige Paar.',
  'transfers.certainty.unconfirmed':
    'Betrag und Datum passen, aber nicht beide Seiten nennen das Konto der anderen. Prüfe das Paar.',
  'transfers.certainty.certain': 'Eindeutig.',
  'transfers.out': 'Ausgang',
  'transfers.in': 'Eingang',
  'transfers.reason': 'Hinweis',
  'transfers.link': 'Verknüpfen',
  'transfers.link.label': 'Paar {from} und {to} verknüpfen',
  'transfers.reject': 'Ablehnen',
  'transfers.reject.label': 'Paar {from} und {to} ablehnen',
  'transfers.existing': 'Verknüpfte Umbuchungen',
  'transfers.existing.table': 'Verknüpfte Umbuchungen',
  'transfers.existing.none': 'Noch keine Umbuchungen verknüpft.',
  'transfers.existing.total': '{count} Umbuchungen',
  'transfers.unlink': 'Lösen',
  'transfers.unlink.label': 'Umbuchung {from} und {to} lösen',
  'transfers.unlink.single.label': 'Einseitige Umbuchung {from} lösen',
  'transfers.source': 'Herkunft',
  'transfers.source.auto': 'Gefunden',
  'transfers.source.manual': 'Von dir',
  'transfers.action.failed': 'Aktion fehlgeschlagen',

  'nav.dashboard': 'Übersicht',
  'nav.categoryReport': 'Nach Kategorie',
  'dash.heading': 'Übersicht',
  'dash.description':
    'Nur gebuchte Umsätze; Umbuchungen zwischen eigenen Konten und vorgemerkte Umsätze zählen nicht mit. Jede Zahl der Tabelle führt zu den zugehörigen Umsätzen.',
  'dash.account': 'Konto',
  'dash.account.all': 'Alle Konten',
  'dash.months': 'Zeitraum',
  'dash.months.option': 'Letzte {count} Monate',
  'dash.loading': 'Übersicht wird geladen …',
  'dash.failed': 'Die Übersicht konnte nicht geladen werden',
  'dash.empty':
    'Noch keine gebuchten Umsätze. Importiere zuerst einen Kontoauszug.',
  'dash.currency': 'Währung {currency}',
  'dash.currency.note':
    'Die Währungen werden nicht zusammengerechnet; jede hat ihren eigenen Abschnitt.',
  'dash.incomplete.alert':
    'Mindestens ein Monat ist unvollständig: Die Importe decken nicht alle Tage ab oder der Monat ist noch nicht vorbei. Diese Zahlen können sich noch ändern. Auf der Seite „Import“ kannst du pro Konto angeben, bis wann es aktuell ist.',
  'dash.gap': '{account}: keine Daten vom {start} bis {end}',
  'dash.gaps.heading': 'Lücken in den Importen',
  'dash.uncategorized.alert':
    'Ohne Kategorie: {amount} in {count} Umsätzen. Sie zählen in allen Summen mit.',
  'dash.uncategorized.show': 'Ohne Kategorie anzeigen',
  'dash.months.heading': 'Einnahmen und Ausgaben pro Monat',
  'dash.months.table': 'Einnahmen, Ausgaben und Differenz pro Monat',
  'dash.months.table.toggle': 'Tabelle',
  'dash.col.month': 'Monat',
  'dash.col.income': 'Einnahmen',
  'dash.col.expense': 'Ausgaben',
  'dash.col.net': 'Differenz',
  'dash.col.count': 'Umsätze',
  'dash.col.note': 'Hinweis',
  'dash.incomplete': 'unvollständig',
  'dash.currentUntil': 'aktuell bis {day}',
  'dash.complete': 'vollständig',
  'dash.chart.bars': 'Säulendiagramm der Einnahmen und Ausgaben pro Monat',
  'dash.chart.largest': 'Größter Wert: {amount}',
  'dash.series.income': 'Einnahmen',
  'dash.series.expense': 'Ausgaben (schraffiert)',
  'dash.categories.heading': 'Nach Kategorie',
  'dash.categories.description':
    'Ausgaben sind negativ; eine Erstattung verringert die Kategorie. Unterkategorien sind in ihrer Hauptkategorie enthalten.',
  'dash.categories.table': 'Beträge pro Kategorie und Monat',
  'dash.col.category': 'Kategorie',
  'dash.col.total': 'Summe',
  'dash.col.change': 'Änderung zum Vormonat',
  'dash.category.none': 'Ohne Kategorie',
  'dash.show': '{what} anzeigen',
  'dash.show.income': 'Einnahmen {month}',
  'dash.show.expense': 'Ausgaben {month}',
  'dash.show.month': 'Umsätze {month}',
  'dash.show.category': '{category} {month}',
  'dash.show.category.total': '{category} insgesamt',
  'dash.col.date': 'Datum',
  'dash.col.account': 'Konto',
  'dash.worth.heading': 'Gesamtsaldo',
  'dash.worth.loading': 'Gesamtsaldo wird geladen …',
  'dash.worth.failed': 'Der Gesamtsaldo konnte nicht geladen werden',
  'dash.worth.none':
    'Noch kein Kontostand bekannt. Er kommt aus importierten Kontoauszügen, aus den Buchungen eines Bausparvertrags oder aus den Umsätzen eines Depots.',
  'dash.worth.total': 'Gesamt {currency}',
  'dash.worth.table': 'Wert der einzelnen Konten',
  'dash.worth.col.basis': 'Grundlage',
  'dash.worth.col.asOf': 'Stand',
  'dash.worth.col.value': 'Wert',
  'dash.worth.col.total': 'Gesamt',
  'dash.worth.basis.stated': 'Saldo laut Auszug',
  'dash.worth.basis.computed': 'aus den Buchungen berechnet',
  'dash.worth.basis.computed.incomplete':
    'unvollständig: Das Guthaben ist negativ, es fehlen also Buchungen',
  'dash.worth.part.holdings': '{account} – Depot',
  'dash.worth.part.cash': '{account} – Guthaben',
  'dash.worth.cash.note':
    'Der Export eines Depots nennt keinen Kontostand. Das Guthaben ist deshalb die Summe aller importierten Buchungen und stimmt nur, wenn sie bis zur Eröffnung zurückreichen.',
  'dash.worth.basis.market': 'Kurswert',
  'dash.worth.basis.cost': 'Einstandswert, kein Kurswert',
  'dash.worth.basis.cost.incomplete':
    'unvollständig: mehr verkauft als gekauft, oder der Kaufpreis einer Einbuchung fehlt',
  'dash.worth.missing':
    'Ohne bekannten Wert und daher nicht mitgezählt: {accounts}',
  'dash.worth.history.heading': 'Verlauf',
  'dash.worth.history.description':
    'Jedes Konto zählt ab seinem ersten bekannten Wert und behält ihn bis zum nächsten; dazwischen wird nichts geschätzt. Wertpapiere zählen bis zu ihrem ersten abgerufenen Kurs mit dem Einstandswert, danach mit dem Kurswert; an diesem Tag kann der Verlauf springen. Währungen werden nicht zusammengerechnet.',
  'dash.worth.history.chart': 'Liniendiagramm des Gesamtsaldos {currency}',
  'dash.worth.history.table': 'Gesamtsaldo {currency} im Verlauf',

  'nav.recurring': 'Abos und Daueraufträge',
  'recurring.heading': 'Wiederkehrende Zahlungen',
  'recurring.description':
    'Die App erkennt Ausgaben, die in gleichem Abstand wiederkehren: wöchentlich, monatlich, vierteljährlich oder jährlich. Du bestätigst oder lehnst jeden Vorschlag ab; deine Entscheidung gilt auch für spätere Importe. Vorgemerkte Umsätze und Umbuchungen zählen nicht mit.',
  'recurring.loading': 'Wiederkehrende Zahlungen werden gesucht …',
  'recurring.failed': 'Wiederkehrende Zahlungen konnten nicht geladen werden',
  'recurring.action.failed': 'Aktion fehlgeschlagen',
  'recurring.search': 'Erneut suchen',
  'recurring.totals': 'Laufende Kosten',
  'recurring.totals.line':
    '{currency}: {monthly} pro Monat, {yearly} pro Jahr ({count} laufende Reihen)',
  'recurring.suggestions': 'Vorschläge',
  'recurring.suggestions.none':
    'Keine Vorschläge, über die du entscheiden musst.',
  'recurring.series': 'Bestätigte Reihen',
  'recurring.series.none': 'Noch keine Reihe bestätigt.',
  'recurring.candidates': 'Kündigungskandidaten',
  'recurring.candidates.description':
    'Bestätigte, laufende Reihen, bei denen etwas auffällt. Die App kündigt nichts; sie nennt nur den Grund.',
  'recurring.candidates.none': 'Zur Zeit fällt nichts auf.',
  'recurring.rejected': 'Abgelehnt',
  'recurring.rejected.none': 'Nichts abgelehnt.',
  'recurring.interval.weekly': 'wöchentlich',
  'recurring.interval.monthly': 'monatlich',
  'recurring.interval.quarterly': 'vierteljährlich',
  'recurring.interval.yearly': 'jährlich',
  'recurring.unnamed': 'Ohne Namen',
  'recurring.basis.mandate':
    'Erkannt an Gläubiger-ID und Mandatsreferenz: {count} Zahlungen, {interval}, vom {first} bis {last}.',
  'recurring.basis.merchant':
    'Erkannt am Händler im Verwendungszweck: {count} Zahlungen, {interval}, vom {first} bis {last}.',
  'recurring.basis.counterparty':
    'Erkannt am Zahlungsempfänger: {count} Zahlungen, {interval}, vom {first} bis {last}.',
  'recurring.amount': 'Aktueller Betrag',
  'recurring.monthly': 'Pro Monat',
  'recurring.yearly': 'Pro Jahr',
  'recurring.next': 'Nächste Zahlung',
  'recurring.next.none': 'Keine erwartet',
  'recurring.ended': 'Beendet',
  'recurring.missed': '{count} erwartete Zahlungen sind ausgeblieben.',
  'recurring.priceChange': 'Preisänderung am {day}: von {from} auf {to}',
  'recurring.reason.price_increase': 'Der Preis ist zuletzt gestiegen.',
  'recurring.reason.missed':
    'Erwartete Zahlungen sind ausgeblieben. Vielleicht ist die Reihe schon gekündigt.',
  'recurring.reason.several_contracts':
    'Es laufen mehrere Verträge beim selben Zahlungsempfänger.',
  'recurring.payments': 'Zahlungen anzeigen',
  'recurring.payments.hide': 'Zahlungen ausblenden',
  'recurring.payments.label': 'Zahlungen von {name}',
  'recurring.payments.date': 'Datum',
  'recurring.payments.amount': 'Betrag',
  'recurring.payments.purpose': 'Verwendungszweck',
  'recurring.confirm': 'Bestätigen',
  'recurring.confirm.label': 'Vorschlag {name} bestätigen',
  'recurring.reject': 'Ablehnen',
  'recurring.reject.label': 'Vorschlag {name} ablehnen',
  'recurring.end': 'Beenden',
  'recurring.end.label': '{name} beenden',
  'recurring.resume': 'Wieder aufnehmen',
  'recurring.resume.label': '{name} wieder aufnehmen',
  'recurring.forget': 'Entscheidung zurücknehmen',
  'recurring.forget.label': 'Entscheidung über {name} zurücknehmen',
  'recurring.contract': 'Bezahlt den Vertrag {name}',
  'recurring.createContract': 'Als Vertrag anlegen',
  'recurring.createContract.label': 'Vertrag aus {name} anlegen',
  'recurring.forget.title': 'Entscheidung zurücknehmen?',
  'recurring.forget.text':
    '{name} bezahlt den Vertrag {contract}. Wenn du die Entscheidung zurücknimmst, verliert der Vertrag diese Zahlungen und der Vergleich mit dem vereinbarten Preis entfällt. Du kannst die Reihe später wieder bestätigen und verknüpfen.',
  'recurring.forget.confirm': 'Zurücknehmen und Verknüpfung lösen',
  'recurring.forget.documents':
    'Mit {name} verknüpfte Dokumente aus Paperless: {count}. Wenn du die Entscheidung zurücknimmst, werden diese Verknüpfungen entfernt. Die Dokumente in Paperless bleiben erhalten.',
  'recurring.forget.documents.confirm': 'Zurücknehmen und Verknüpfungen entfernen',
  'recurring.merge.label': '{name} zusammenführen mit',
  'recurring.merge': 'Zusammenführen',
  'recurring.merge.button.label':
    '{name} mit der gewählten Reihe zusammenführen',
  'nav.securities': 'Wertpapiere',
  'securities.heading': 'Wertpapiere',
  'securities.description':
    'Bestand und investiertes Geld je Wertpapier, aus den importierten Käufen und Verkäufen. Wert und Gewinn/Verlust gibt es, sobald ein Kurs abgerufen wurde.',
  'securities.loading': 'Bestände werden geladen …',
  'securities.failed': 'Bestände konnten nicht geladen werden',
  'securities.none':
    'Noch keine Käufe importiert. Lege unter „Konten“ ein Konto der Art Depot an und importiere den Export deines Brokers.',
  'securities.table': 'Bestände von {account}',
  'securities.column.security': 'Wertpapier',
  'securities.column.quantity': 'Stück',
  'securities.column.price': 'Kurs',
  'securities.column.value': 'Wert',
  'securities.column.gain': 'Gewinn/Verlust',
  'securities.price.none': 'kein Kurs',
  'securities.price.asOf': '{date}, {exchange}',
  'securities.price.crypto': 'Krypto',
  'securities.price.converted': 'aus {currency} umgerechnet',
  'securities.prices.off':
    'Der Kursabruf ist ausgeschaltet. Du kannst ihn in den Einstellungen einschalten.',
  'securities.prices.last':
    'Kurse zuletzt abgerufen: {time}. Es sind Schlusskurse von EODHD in der Währung der Käufe, bei BTC und ETH aus USD umgerechnet; Gewinn/Verlust ist der Wert abzüglich des investierten Geldes.',
  'securities.prices.never': 'Es wurden noch keine Kurse abgerufen.',
  'securities.prices.refresh': 'Kurse aktualisieren',
  'securities.prices.refreshing': 'Kurse werden abgerufen …',
  'securities.prices.failed': 'Der Kursabruf ist nicht vollständig',
  'securities.prices.problem':
    'Der letzte Kursabruf am {time} ist gescheitert: {problem}',
  'securities.column.invested': 'Investiert',
  'securities.column.bought': 'Gekauft',
  'securities.column.sold': 'Verkauft',
  'securities.column.realized': 'Realisiert',
  'securities.realized.hint':
    'Realisiert: Verkaufserlös abzüglich der Durchschnittskosten der verkauften Stücke, ohne Gebühren und Steuern. Zur Wertentwicklung der gehaltenen Stücke sagt das nichts.',
  'securities.column.last': 'Letzte Buchung',
  'securities.incomplete':
    'Mehr verkauft als importiert: Der Export beginnt zu spät.',
  'securities.closed': 'Verkauft',
  'securities.costMissing': 'Kaufpreis fehlt',
  'securities.costMissing.hint':
    'Bei mindestens einem Wertpapier fehlt der Kaufpreis einer Einbuchung, etwa aus einem Depotübertrag. Investiertes und realisiertes Geld stimmen dort noch nicht. Suche in den Umsätzen nach dem Wertpapier und trage den Kaufpreis in den Details der Einbuchung ein.',
  'securities.isinMissing': 'ISIN fehlt',
  'securities.isinMissing.hint':
    'Für Wertpapiere ohne ISIN kann kein Kurs abgerufen werden. Der Export nennt nur die WKN: Trage die ISIN in der Tabelle ein und aktualisiere danach die Kurse.',
  'securities.isin': 'ISIN {isin}',
  'isin.enter': 'ISIN eintragen',
  'isin.enter.label': 'ISIN für {name} eintragen',
  'isin.change': 'ISIN ändern',
  'isin.change.label': 'ISIN für {name} ändern',
  'isin.title': 'ISIN des Wertpapiers',
  'isin.security': '{name}, WKN {wkn}',
  'isin.label': 'ISIN',
  'isin.hint':
    'Sie steht in der Abrechnung oder in der Depotansicht deiner Bank und bleibt bei weiteren Importen erhalten. Für den Kursabruf wird sie an EODHD übertragen. Ein leeres Feld entfernt sie.',
  'isin.save': 'ISIN speichern',
  'isin.failed': 'ISIN konnte nicht gespeichert werden',
  'nav.buildingSavings': 'Bausparverträge',
  'savings.heading': 'Bausparverträge',
  'savings.description':
    'Konten der Art Bausparvertrag mit ihren Vertragsdaten. Das Guthaben wird aus allen importierten Buchungen berechnet und stimmt nur, wenn die Importe bis zum Vertragsbeginn zurückreichen.',
  'savings.loading': 'Bausparverträge werden geladen …',
  'savings.failed': 'Bausparverträge konnten nicht geladen werden',
  'savings.none':
    'Noch kein Bausparvertrag. Lege unter „Konten“ ein Konto der Art Bausparvertrag an.',
  'savings.terms': 'Vertragsdaten von {account}',
  'savings.balance': 'Bausparguthaben',
  'savings.balance.none': 'Noch keine Buchungen importiert',
  'savings.balance.asOf': 'berechnet, letzte Buchung am {date}',
  'savings.field.sum': 'Bausparsumme',
  'savings.field.currency': 'Währung',
  'savings.field.tariff': 'Tarif',
  'savings.field.start': 'Vertragsbeginn',
  'savings.field.rate': 'Guthabenzinssatz in %',
  'savings.field.rating': 'Bewertungszahl',
  'savings.field.ratingDate': 'Bewertungszahl zum',
  'savings.rate': '{rate} %',
  'savings.rating': '{figure} zum {date}',
  'savings.unknown': 'nicht angegeben',
  'savings.edit': 'Vertragsdaten bearbeiten',
  'savings.edit.label': 'Vertragsdaten von {account} bearbeiten',
  'savings.dialog': 'Vertragsdaten von {account}',
  'savings.save': 'Speichern',
  'savings.cancel': 'Abbrechen',
  'savings.problem.amount': 'Gib einen Betrag größer als null wie 30.000,00 ein.',
  'savings.problem.currency': 'Gib einen Währungscode wie EUR ein.',
  'savings.problem.rate': 'Gib einen Zinssatz zwischen 0 und 100 mit höchstens vier Nachkommastellen ein, etwa 0,1.',
  'savings.problem.rating': 'Gib eine Zahl ab 0 mit höchstens sechs Nachkommastellen ein.',
  'savings.problem.ratingDate': 'Die Bewertungszahl braucht ihren Stichtag.',
  'savings.problem.ratingFigure': 'Zum Stichtag gehört eine Bewertungszahl.',
  'nav.backup': 'Datensicherung',
  'backup.heading': 'Datensicherung',
  'backup.description':
    'Die Sicherung enthält alle Daten der App: Konten, Umsätze, Kategorien, Regeln und deine Entscheidungen. Sie ist mit einer eigenen Passphrase verschlüsselt und lässt sich damit auch ohne den Schlüssel im Schlüsselbund wiederherstellen, etwa auf einem neuen Rechner.',
  'backup.warning':
    'Ohne die Passphrase ist die Sicherung verloren. Bewahre die Passphrase getrennt von der Sicherung auf, zum Beispiel in einem Passwortmanager.',
  'backup.form': 'Sicherung erstellen',
  'backup.passphrase': 'Passphrase',
  'backup.passphrase.hint': 'Mindestens {count} Zeichen.',
  'backup.repeat': 'Passphrase wiederholen',
  'backup.problem.short': 'Die Passphrase muss mindestens {count} Zeichen lang sein.',
  'backup.problem.blank': 'Die Passphrase darf nicht nur aus Leerzeichen bestehen.',
  'backup.problem.different': 'Die beiden Eingaben stimmen nicht überein.',
  'backup.download': 'Sicherung herunterladen',
  'backup.saved':
    'Die Sicherung {name} wurde gespeichert. Lege sie an einen Ort außerhalb dieses Rechners.',
  'backup.failed': 'Die Sicherung konnte nicht erstellt werden',
  'autoBackup.heading': 'Automatische Sicherung',
  'autoBackup.description':
    'Die App schreibt verschlüsselte Sicherungen selbst in einen Ordner deiner Wahl, am besten auf einer anderen Festplatte oder einer eingebundenen Netzwerkfreigabe. Sie sichert nur, während sie läuft, und holt eine verpasste Sicherung beim nächsten Start nach.',
  'autoBackup.loading': 'Einstellungen werden geladen',
  'autoBackup.failed':
    'Die automatische Sicherung konnte nicht geladen werden',
  'autoBackup.off': 'Die automatische Sicherung ist ausgeschaltet.',
  'autoBackup.none': 'Es gibt noch keine automatische Sicherung.',
  'autoBackup.last': 'Letzte Sicherung: {time} ({file})',
  'autoBackup.current': 'Zuletzt geprüft und aktuell: {time}',
  'autoBackup.problem': 'Der letzte Versuch am {time} ist gescheitert: {problem}',
  'autoBackup.stale':
    'Seit mehr als zwei Intervallen gibt es keine aktuelle Sicherung.',
  'autoBackup.sameDisk':
    'Der Ordner liegt auf derselben Festplatte wie die Daten. Fällt sie aus, sind auch die Sicherungen verloren.',
  'autoBackup.run': 'Jetzt sichern',
  'autoBackup.runFailed': 'Die Sicherung konnte nicht gestartet werden',
  'autoBackup.form': 'Automatische Sicherung einrichten',
  'autoBackup.enabled': 'Automatisch sichern',
  'autoBackup.folder': 'Ordner',
  'autoBackup.folder.hint':
    'Vollständiger Pfad, etwa /media/sicherung/finanzen. Nicht im Repository.',
  'autoBackup.interval': 'Intervall',
  'autoBackup.interval.daily': 'Täglich',
  'autoBackup.interval.weekly': 'Wöchentlich',
  'autoBackup.keep': 'Anzahl aufbewahrter Sicherungen',
  'autoBackup.problem.keep': 'Gib eine Anzahl von 1 bis 100 ein.',
  'autoBackup.passphrase.warning':
    'Die Passphrase liegt im Schlüsselbund dieses Computers, damit die App ohne dich sichern kann. Fällt die Festplatte aus, ist sie dort verloren: Bewahre sie zusätzlich an einem anderen Ort auf, etwa in einem Passwort-Manager. Ohne sie lässt sich keine Sicherung wiederherstellen.',
  'autoBackup.passphrase.stored':
    'Eine Passphrase ist gespeichert. Leer lassen, um sie zu behalten.',
  'autoBackup.save': 'Speichern',
  'autoBackup.saveFailed': 'Die Einstellungen konnten nicht gespeichert werden',
  'backup.restore.heading': 'Wiederherstellen',
  'backup.restore.description':
    'Beende die App und führe im Ordner backend diesen Befehl aus. Er fragt nach der Passphrase, prüft die Sicherung vollständig und ersetzt erst dann die Daten.',
  'backup.restore.command': 'uv run finance-overview --restore <Datei>',
  'backup.restore.previous':
    'Die bisherigen Daten bleiben als Kopie neben der Datenbank erhalten. Fehlt der Schlüssel im Schlüsselbund, legt die Wiederherstellung einen neuen an.',
  'tx.kind.buy': 'Kauf',
  'tx.kind.sell': 'Verkauf',
  'tx.kind.savings_plan': 'Sparplan',
  'tx.kind.dividend': 'Dividende',
  'tx.kind.interest': 'Zinsen',
  'tx.kind.deposit': 'Einzahlung',
  'tx.kind.withdrawal': 'Auszahlung',
  'tx.kind.fee': 'Gebühr',
  'tx.kind.tax': 'Steuer',
  'tx.kind.transfer_in': 'Einbuchung',
  'tx.kind.transfer_out': 'Ausbuchung',
  'cost.label': 'Kaufpreis gesamt in {currency}',
  'cost.hint':
    'Was die Stücke dieser Einbuchung zusammen gekostet haben. Der Export nennt das nicht. Bleibt bei weiteren Importen erhalten.',
  'cost.invalid': 'Gib einen Betrag wie 1.234,50 ein.',
  'cost.save': 'Kaufpreis speichern',
  'cost.saving': 'Wird gespeichert …',
  'cost.saved': 'Kaufpreis gespeichert.',
  'cost.failed': 'Kaufpreis konnte nicht gespeichert werden',
  'tx.totals.movements':
    '{count} Käufe, Verkäufe, Ein- und Auszahlungen sowie Ein- und Ausbuchungen sind nicht eingerechnet.',
  'detail.kind': 'Art',
  'detail.symbol': 'ISIN oder Symbol',
  'detail.security': 'Wertpapier',
  'detail.quantity': 'Stück',
  'detail.price': 'Kurs',
  'nav.contracts': 'Verträge',
  'contracts.heading': 'Verträge und Kündigungsfristen',
  'contracts.description':
    'Lege Verträge wie Versicherungen, Abos oder Strom mit ihren Laufzeiten an. Die App berechnet daraus das nächste mögliche Vertragsende und den letzten Tag, an dem die Kündigung beim Anbieter eingegangen sein muss. Die Daten sind eine Hilfe auf Grundlage deiner Angaben, keine Rechtsberatung. Die App sendet nichts an Anbieter.',
  'contracts.loading': 'Verträge werden geladen …',
  'contracts.failed': 'Verträge konnten nicht geladen werden',
  'contracts.action.failed': 'Aktion fehlgeschlagen',
  'contracts.create': 'Vertrag anlegen',
  'contracts.none': 'Noch kein Vertrag angelegt.',
  'contracts.edit': 'Bearbeiten',
  'contracts.edit.label': '{name} bearbeiten',
  'contracts.delete': 'Löschen',
  'contracts.delete.label': '{name} löschen',
  'contracts.delete.title': 'Vertrag löschen?',
  'contracts.delete.text':
    '{name} wird gelöscht. Das lässt sich nicht rückgängig machen. Umsätze und Zahlungsreihen bleiben erhalten.',
  'contracts.delete.documents':
    'Verknüpfte Dokumente aus Paperless: {count}. Die Verknüpfungen werden entfernt, die Dokumente in Paperless bleiben erhalten.',
  'contracts.delete.confirm': 'Endgültig löschen',
  'contracts.cancel': 'Abbrechen',
  'contracts.save': 'Speichern',
  'contracts.dialog.create': 'Vertrag anlegen',
  'contracts.dialog.edit': 'Vertrag bearbeiten',
  'contracts.field.name': 'Bezeichnung',
  'contracts.field.provider': 'Anbieter',
  'contracts.field.number': 'Vertragsnummer',
  'contracts.field.number.hint': 'Erscheint nie im Kalenderexport.',
  'contracts.field.category': 'Kategorie',
  'contracts.field.category.none': 'Keine Kategorie',
  'contracts.field.start': 'Vertragsbeginn',
  'contracts.field.minimumTerm': 'Mindestlaufzeit',
  'contracts.field.renewal': 'Nach der Mindestlaufzeit',
  'contracts.field.renewal.unknown': 'Unbekannt',
  'contracts.field.renewalPeriod': 'Verlängerung um',
  'contracts.field.notice': 'Kündigungsfrist',
  'contracts.field.count': 'Anzahl',
  'contracts.field.unit': 'Einheit',
  'contracts.field.price': 'Preis',
  'contracts.field.currency': 'Währung',
  'contracts.field.interval': 'Zahlweise',
  'contracts.field.interval.unknown': 'Unbekannt',
  'contracts.field.manual': 'Eigene Daten, zum Beispiel aus einem Schreiben des Anbieters',
  'contracts.field.manual.hint':
    'Ein eigenes Vertragsende ersetzt Beginn und Mindestlaufzeit; spätere Verlängerungen zählen ab diesem Ende. Eine eigene Frist gilt nur für dieses Ende.',
  'contracts.field.manualEnd': 'Eigenes Vertragsende',
  'contracts.field.manualDeadline': 'Eigene Kündigungsfrist bis',
  'contracts.field.status': 'Stand',
  'contracts.field.cancelledOn': 'Gekündigt am',
  'contracts.field.series': 'Zahlungsreihen zu diesem Vertrag',
  'contracts.field.series.none':
    'Keine bestätigte Zahlungsreihe frei. Bestätige Reihen unter „Abos und Daueraufträge“.',
  'contracts.field.terms': 'Laufzeit',
  'contracts.field.payment': 'Zahlung',
  'contracts.problem.required': 'Gib eine Bezeichnung ein.',
  'contracts.problem.count': 'Gib eine ganze Zahl ab 0 ein.',
  'contracts.problem.renewal_count': 'Gib eine ganze Zahl ab 1 ein.',
  'contracts.problem.amount': 'Gib einen Betrag wie 12,50 ein.',
  'contracts.problem.currency': 'Gib einen Währungscode wie EUR ein.',
  'contracts.problem.manual_end': 'Eine eigene Frist braucht ein eigenes Vertragsende.',
  'contracts.problem.manual_order': 'Die Frist muss vor dem Vertragsende liegen.',
  'contracts.unit.days': 'Tage',
  'contracts.unit.weeks': 'Wochen',
  'contracts.unit.months': 'Monate',
  'contracts.unit.years': 'Jahre',
  'contracts.renewal.none': 'Endet automatisch',
  'contracts.renewal.fixed': 'Verlängert sich automatisch',
  'contracts.renewal.indefinite': 'Läuft unbefristet weiter, jederzeit kündbar',
  'contracts.status.active': 'Läuft',
  'contracts.status.cancelled': 'Gekündigt',
  'contracts.status.ended': 'Beendet',
  'contracts.interval.weekly': 'wöchentlich',
  'contracts.interval.monthly': 'monatlich',
  'contracts.interval.quarterly': 'vierteljährlich',
  'contracts.interval.half_yearly': 'halbjährlich',
  'contracts.interval.yearly': 'jährlich',
  'contracts.duration': '{count} {unit}',
  'contracts.end': 'Nächstes mögliches Vertragsende',
  'contracts.end.cancelled': 'Vertragsende',
  'contracts.end.none': 'Endet am',
  'contracts.deadline': 'Kündigung muss eingegangen sein bis',
  'contracts.deadline.anyTime': 'Jederzeit kündbar; bei Kündigung heute endet der Vertrag am {day}.',
  'contracts.dueSoon': 'Frist bald',
  'contracts.over': 'Die Laufzeit ist vorbei.',
  'contracts.missed':
    'Die Kündigungsfrist für ein Ende zum {end} ist am {deadline} abgelaufen; der Vertrag hat sich verlängert.',
  'contracts.incomplete': 'Unvollständig',
  'contracts.incomplete.text':
    'Ohne diese Angaben zeigt die App keine Frist: {fields}.',
  'contracts.missing.start': 'Vertragsbeginn',
  'contracts.missing.minimum_term': 'Mindestlaufzeit',
  'contracts.missing.renewal': 'was nach der Mindestlaufzeit geschieht',
  'contracts.missing.renewal_period': 'Verlängerungszeitraum',
  'contracts.missing.notice_period': 'Kündigungsfrist',
  'contracts.missing.cancelled_on': 'Tag der Kündigung',
  'contracts.steps': 'So wurden die Daten berechnet',
  'contracts.steps.label': 'Berechnung für {name}',
  'contracts.step.start': 'Vertragsbeginn am {day}',
  'contracts.step.minimum_term': 'plus Mindestlaufzeit von {duration}: Ende am {day}',
  'contracts.step.manual_end': 'Eigenes Vertragsende: {day}',
  'contracts.step.renewals': 'plus {times}-mal Verlängerung um {duration}: Ende am {day}',
  'contracts.step.notice_period':
    'minus Kündigungsfrist von {duration}: Eingang spätestens am {day}',
  'contracts.step.manual_deadline': 'Eigene Kündigungsfrist: {day}',
  'contracts.step.any_time':
    'Kündigung heute plus Frist von {duration}: Ende am {day}',
  'contracts.step.cancelled_on': 'Gekündigt am {day}',
  'contracts.provider': 'Anbieter: {provider}',
  'contracts.price': 'Vereinbart: {price} {interval}',
  'contracts.series': 'Zahlungsreihen: {names}',
  'contracts.comparison.compared':
    'Pro Jahr vereinbart {agreed}, laut Zahlungen {paid}. Unterschied: {difference}.',
  'contracts.comparison.equal': 'Pro Jahr vereinbart und gezahlt: {agreed}.',
  'contracts.comparison.different_currency':
    'Die Zahlungen laufen in einer anderen Währung als der Preis; ein Vergleich ist nicht möglich.',
  'contracts.lead': 'Vorlaufzeit für Fristen',
  'contracts.lead.days': 'Tage vorher',
  'contracts.lead.hint':
    'So viele Tage vor einer Frist erscheint sie auf der Übersicht; der Kalenderexport erinnert ebenso früh.',
  'contracts.lead.save': 'Übernehmen',
  'contracts.lead.problem': 'Gib eine ganze Zahl von 0 bis {max} ein.',
  'contracts.lead.saved': 'Vorlaufzeit gespeichert.',
  'contracts.export': 'Kalenderexport',
  'contracts.export.description':
    'Die Datei enthält die nächste Kündigungsfrist jedes laufenden Vertrags als ganztägigen Termin mit Erinnerung. Ohne Häkchen heißt jeder Termin nur „Kündigungsfrist“; Beträge und Vertragsnummern stehen nie darin. Exportiere nach Änderungen neu.',
  'contracts.export.names': 'Namen der Verträge in die Termine schreiben',
  'contracts.export.download': 'Kalenderdatei herunterladen',
  'contracts.export.none': 'Kein laufender Vertrag hat eine berechnete Frist.',
  'contracts.export.saved': '{count} Fristen wurden in {name} gespeichert.',
  'contracts.calendar.neutral': 'Kündigungsfrist',
  'contracts.calendar.named': 'Kündigungsfrist: {name}',
  'contracts.calendar.description':
    'Letzter Tag, an dem eine Kündigung beim Anbieter eingegangen sein muss. Einzelheiten stehen in der Finanzübersicht.',
  'dash.deadlines.heading': 'Anstehende Kündigungsfristen',
  'dash.deadlines.due': '{name}: Kündigung bis {deadline}, sonst Verlängerung über den {end} hinaus.',
  'dash.deadlines.failed': 'Kündigungsfristen konnten nicht geladen werden',
  'error.contract_not_found.message': 'Diesen Vertrag gibt es nicht mehr.',
  'error.contract_not_found.next': 'Aktualisiere die Seite.',
  'error.series_not_confirmed.message':
    'Nur bestätigte Zahlungsreihen lassen sich mit einem Vertrag verbinden.',
  'error.series_not_confirmed.next': 'Aktualisiere die Seite.',
  'error.series_linked.message':
    'Eine der Zahlungsreihen gehört schon zu einem anderen Vertrag.',
  'error.series_linked.next':
    'Löse sie zuerst beim anderen Vertrag oder wähle eine andere Reihe.',
  'error.invalid_contract_sum.message':
    'Die Bausparsumme ist kein gültiger Betrag.',
  'error.invalid_contract_sum.next':
    'Gib einen Betrag größer als null mit höchstens so vielen Nachkommastellen ein, wie die Währung hat, und einen unterstützten Währungscode.',
  'error.invalid_cost.message': 'Der Kaufpreis ist kein gültiger Betrag.',
  'error.invalid_cost.next':
    'Gib einen Betrag ohne Vorzeichen mit höchstens so vielen Nachkommastellen ein, wie die Währung hat.',
  'error.cost_not_allowed.message':
    'Nur Einbuchungen von Wertpapieren haben einen eigenen Kaufpreis.',
  'error.cost_not_allowed.next':
    'Öffne die Einbuchung, zu der der Kaufpreis gehört.',
  'error.invalid_isin.message': 'Das ist keine gültige ISIN.',
  'error.invalid_isin.next':
    'Prüfe die Eingabe auf Tippfehler: Eine ISIN hat zwei Buchstaben und zehn weitere Zeichen, das letzte ist eine Prüfziffer.',
  'error.isin_not_allowed.message':
    'Dieses Wertpapier braucht keine eigene ISIN.',
  'error.isin_not_allowed.next':
    'Trage ISINs nur bei Wertpapieren ein, die mit ihrer WKN importiert wurden.',
  'error.security_not_found.message': 'Dieses Wertpapier gibt es nicht mehr.',
  'error.security_not_found.next': 'Lade die Seite neu.',
  'error.invalid_price.message': 'Der Preis ist kein gültiger Betrag.',
  'error.invalid_price.next':
    'Gib einen Betrag ohne Vorzeichen mit höchstens so vielen Nachkommastellen ein, wie die Währung hat, und einen unterstützten Währungscode.',
  'error.keyring_unavailable.message':
    'Der Schlüsselbund des Betriebssystems ist nicht erreichbar.',
  'error.keyring_unavailable.next':
    'Entsperre den Schlüsselbund und versuche es noch einmal.',
  'error.invalid_paperless_url.message': 'Die Adresse ist ungültig.',
  'error.invalid_paperless_url.next':
    'Gib sie mit http:// oder https:// ein, zum Beispiel http://localhost:8010, ohne Benutzername, Fragezeichen oder Raute.',
  'error.insecure_paperless_url.message':
    'Eine Adresse auf einem anderen Rechner braucht HTTPS.',
  'error.insecure_paperless_url.next':
    'Ohne HTTPS könnte jeder im Netz das Token mitlesen. Richte HTTPS für Paperless ein und gib die Adresse mit https:// ein.',
  'error.remote_not_confirmed.message':
    'Die Adresse liegt nicht auf diesem Rechner.',
  'error.remote_not_confirmed.next':
    'Bestätige im Formular, dass das Token an diesen Rechner gehen darf, und speichere noch einmal.',
  'error.paperless_url_required.message':
    'Zum Einschalten fehlt die Adresse.',
  'error.paperless_url_required.next':
    'Gib die Adresse deiner Paperless-Instanz ein.',
  'error.paperless_disabled.message':
    'Die Verbindung zu Paperless ist ausgeschaltet.',
  'error.paperless_disabled.next':
    'Schalte sie ein und speichere, bevor du sie testest.',
  'error.paperless_token_missing.message': 'Es ist kein Token gespeichert.',
  'error.paperless_token_missing.next':
    'Gib das Token des Paperless-Benutzers ein und speichere.',
  'error.paperless_unreachable.message': 'Paperless ist nicht erreichbar.',
  'error.paperless_unreachable.next':
    'Prüfe, ob Paperless läuft und die Adresse stimmt.',
  'error.paperless_timeout.message':
    'Paperless hat nicht rechtzeitig geantwortet.',
  'error.paperless_timeout.next':
    'Prüfe, ob Paperless läuft, und versuche es später noch einmal.',
  'error.paperless_certificate.message':
    'Das Zertifikat von Paperless ließ sich nicht prüfen.',
  'error.paperless_certificate.next':
    'Verwende ein gültiges Zertifikat für genau diesen Namen. Ungeprüfte Verbindungen sind nicht möglich.',
  'error.paperless_redirect.message':
    'Paperless leitet auf eine andere Adresse weiter.',
  'error.paperless_redirect.next':
    'Weiterleitungen werden nicht verfolgt. Trage die endgültige Adresse ein, etwa mit https:// statt http://.',
  'error.paperless_token_rejected.message':
    'Paperless lehnt das Token ab.',
  'error.paperless_token_rejected.next':
    'Erzeuge in Paperless ein neues Token für den Lese-Benutzer und speichere es hier.',
  'error.paperless_forbidden.message':
    'Der Paperless-Benutzer darf keine Dokumente ansehen.',
  'error.paperless_forbidden.next':
    'Gib dem Benutzer in Paperless das Recht, Dokumente anzusehen.',
  'error.paperless_not_found.message':
    'Unter dieser Adresse antwortet kein Paperless.',
  'error.paperless_not_found.next':
    'Prüfe die Adresse, auch einen Pfad wie /paperless.',
  'error.paperless_unsupported_version.message':
    'Diese Paperless-Version wird nicht unterstützt.',
  'error.paperless_unsupported_version.next':
    'Aktualisiere Paperless-ngx auf eine Version mit API-Version 10 oder neuer.',
  'error.paperless_unexpected_status.message':
    'Paperless meldet einen Fehler.',
  'error.paperless_unexpected_status.next':
    'Prüfe in Paperless, ob alles läuft, und versuche es später noch einmal.',
  'error.paperless_response_too_large.message':
    'Die Antwort von Paperless ist zu groß.',
  'error.paperless_response_too_large.next':
    'Prüfe, ob die Adresse wirklich zu Paperless gehört.',
  'error.paperless_invalid_response.message':
    'Paperless hat eine unerwartete Antwort geschickt.',
  'error.paperless_invalid_response.next':
    'Prüfe, ob die Adresse wirklich zu Paperless gehört.',
  'nav.settings': 'Einstellungen',
  'settings.heading': 'Einstellungen',
  'categorySuggestions.heading': 'Vorschläge des Sprachmodells',
  'categorySuggestions.off':
    'Ein Sprachmodell auf diesem Computer kann Kategorien vorschlagen. Du schaltest es in den Einstellungen ein.',
  'categorySuggestions.hint':
    'Die Vorschläge können falsch sein. Es wird nichts zugeordnet, bevor du es bestätigst. Wenn du die App beendest, gehen offene Vorschläge verloren.',
  'categorySuggestions.loadFailed':
    'Die Vorschläge konnten nicht geladen werden',
  'categorySuggestions.start': 'Vorschläge holen',
  'categorySuggestions.open': 'Noch nicht gefragte Empfänger: {count}',
  'categorySuggestions.progress':
    '{done} von {total} Empfängern gefragt. Du kannst solange weiterarbeiten.',
  'categorySuggestions.progress.label': 'Fortschritt der Vorschläge',
  'categorySuggestions.cancel': 'Abbrechen',
  'categorySuggestions.cancelling':
    'Wird abgebrochen, sobald die laufende Frage beantwortet ist.',
  'categorySuggestions.stopped': 'Der Lauf wurde vorzeitig beendet',
  'categorySuggestions.failed': 'Die Aktion ist fehlgeschlagen',
  'categorySuggestions.unknown':
    'Empfänger ohne Vorschlag, weil der Text keinen Hinweis gibt: {count}',
  'categorySuggestions.more':
    'Weitere Vorschläge folgen, sobald du diese bearbeitet hast: {count}',
  'categorySuggestions.payee': '{name} (Umsätze: {count})',
  'categorySuggestions.category': 'Kategorie für {name}',
  'categorySuggestions.assign': 'Zuordnen',
  'categorySuggestions.assign.label': '{name} zuordnen',
  'categorySuggestions.rule': 'Regel anlegen',
  'categorySuggestions.rule.label': 'Regel für {name} anlegen',
  'categorySuggestions.reject': 'Verwerfen',
  'categorySuggestions.reject.label': 'Vorschlag für {name} verwerfen',
  'localModel.heading': 'Lokales Sprachmodell',
  'localModel.description':
    'Ein Sprachmodell in Ollama auf diesem Computer kann im Posteingang Kategorien vorschlagen. Du bestätigst jeden Vorschlag selbst.',
  'localModel.privacy':
    'Das Modell bekommt Empfänger, Zweck, die Richtung (Einnahme oder Ausgabe) und deine Kategorien, aber keine Beträge und Konten. IBANs und lange Nummern werden entfernt. Die App fragt nur Ollama auf diesem Computer und lehnt Cloud-Modelle ab.',
  'localModel.loadFailed':
    'Die Einstellungen des Sprachmodells konnten nicht geladen werden',
  'localModel.enabled': 'Vorschläge einschalten',
  'localModel.model': 'Modell',
  'localModel.model.hint': 'Der Name, wie ihn „ollama list“ anzeigt.',
  'localModel.save': 'Sprachmodell speichern',
  'localModel.saved': 'Die Einstellungen wurden gespeichert.',
  'localModel.saveFailed':
    'Die Einstellungen konnten nicht gespeichert werden',
  'prices.heading': 'Wertpapierkurse',
  'prices.description':
    'Die App kann Schlusskurse deiner Wertpapiere bei EODHD (eodhd.com) abrufen und damit ihren aktuellen Wert berechnen. Dafür brauchst du dort ein Konto; der kostenlose Tarif erlaubt 20 Abrufe am Tag, einen je Wertpapier. Für BTC und ETH kommt einer für den Wechselkurs dazu.',
  'prices.privacy':
    'Übertragen werden nur die ISINs der Wertpapiere, die du gerade hältst, bei BTC und ETH das Kürzel, und dein Schlüssel. EODHD erfährt damit, welche Wertpapiere dich interessieren, aber keine Stückzahlen oder Beträge.',
  'prices.off': 'Der Kursabruf ist ausgeschaltet. Es wird nichts übertragen.',
  'prices.loadFailed':
    'Die Einstellungen des Kursabrufs konnten nicht geladen werden',
  'prices.form': 'Kursabruf',
  'prices.enabled': 'Kursabruf einschalten',
  'prices.daily': 'Einmal täglich automatisch abrufen, solange die App läuft',
  'prices.key': 'API-Schlüssel',
  'prices.key.hint':
    'Du findest ihn in deinem Konto bei EODHD. Er wird nur im Schlüsselbund gespeichert.',
  'prices.key.stored':
    'Ein Schlüssel ist gespeichert. Leer lassen, um ihn zu behalten.',
  'prices.save': 'Kursabruf speichern',
  'prices.saved': 'Die Einstellungen wurden gespeichert.',
  'prices.saveFailed': 'Die Einstellungen konnten nicht gespeichert werden',
  'prices.deleteKey': 'Schlüssel entfernen',
  'prices.keyDeleted':
    'Der Schlüssel wurde entfernt und der Kursabruf ausgeschaltet.',
  'prices.deleteFailed': 'Der Schlüssel konnte nicht entfernt werden',
  'paperless.heading': 'Paperless-ngx',
  'paperless.description':
    'Die App kann Belege und Verträge aus einer eigenen Paperless-ngx-Instanz lesen. Sie schreibt nie dorthin, und nur der lokale Server spricht mit Paperless, nicht der Browser.',
  'paperless.off':
    'Die Verbindung zu Paperless ist ausgeschaltet. Alles andere funktioniert ohne sie.',
  'paperless.loadFailed': 'Die Einstellungen konnten nicht geladen werden',
  'paperless.form': 'Paperless-Verbindung',
  'paperless.enabled': 'Verbindung einschalten',
  'paperless.url': 'Adresse',
  'paperless.url.hint':
    'Zum Beispiel http://localhost:8010. Eine Adresse auf einem anderen Rechner nur mit https:// und nach Bestätigung.',
  'paperless.url.forgetsToken':
    'Mit einer neuen Adresse wird das gespeicherte Token entfernt, damit es nie an eine andere Instanz geht.',
  'paperless.confirmRemote':
    'Diese Adresse liegt auf einem anderen Rechner. Das Token darf dorthin gesendet werden.',
  'paperless.token': 'API-Token',
  'paperless.token.hint':
    'Das Token eines eigenen Paperless-Benutzers, der Dokumente nur ansehen darf, nicht eines Administrators. Es wird im Schlüsselbund gespeichert.',
  'paperless.token.stored':
    'Ein Token ist im Schlüsselbund gespeichert. Leer lassen, um es zu behalten.',
  'paperless.save': 'Speichern',
  'paperless.saved': 'Die Einstellungen wurden gespeichert.',
  'paperless.saveFailed': 'Die Einstellungen konnten nicht gespeichert werden',
  'paperless.deleteToken': 'Token entfernen',
  'paperless.tokenDeleted': 'Das Token wurde aus dem Schlüsselbund entfernt.',
  'paperless.deleteFailed': 'Das Token konnte nicht entfernt werden',
  'paperless.test': 'Verbindung testen',
  'paperless.test.unsaved': 'Speichere die Änderungen, bevor du testest.',
  'paperless.test.success':
    'Verbunden mit Paperless-ngx {version}. Sichtbare Dokumente: {count}.',
  'paperless.test.successWithoutVersion':
    'Verbunden mit Paperless-ngx (Version nicht genannt). Sichtbare Dokumente: {count}.',
  'paperless.test.failed': 'Die Verbindung zu Paperless klappt nicht',

  'error.prices_disabled.message':
    'Der Kursabruf ist ausgeschaltet.',
  'error.prices_disabled.next':
    'Schalte ihn in den Einstellungen ein.',
  'error.prices_key_missing.message':
    'Es ist kein Schlüssel für den Kursabruf gespeichert.',
  'error.prices_key_missing.next':
    'Gib den Schlüssel in den Einstellungen ein und speichere.',
  'error.prices_unreachable.message':
    'EODHD ist nicht erreichbar.',
  'error.prices_unreachable.next':
    'Prüfe die Internetverbindung und versuche es später erneut.',
  'error.prices_timeout.message':
    'EODHD hat nicht rechtzeitig geantwortet.',
  'error.prices_timeout.next':
    'Versuche es später erneut.',
  'error.prices_certificate.message':
    'Das Zertifikat von EODHD ist ungültig.',
  'error.prices_certificate.next':
    'Es wurde nichts übertragen. Prüfe Uhrzeit und Netzwerk.',
  'error.prices_redirect.message':
    'EODHD leitet auf eine andere Adresse um.',
  'error.prices_redirect.next':
    'Die App folgt Umleitungen nicht. Versuche es später erneut.',
  'error.prices_key_rejected.message':
    'EODHD lehnt den Schlüssel ab.',
  'error.prices_key_rejected.next':
    'Prüfe den Schlüssel in den Einstellungen und deinen Tarif bei EODHD.',
  'error.prices_limit_reached.message':
    'Die Abrufe für heute sind aufgebraucht.',
  'error.prices_limit_reached.next':
    'Versuche es morgen erneut. Bereits erhaltene Kurse bleiben gespeichert.',
  'error.prices_unexpected_status.message':
    'EODHD meldet einen Fehler.',
  'error.prices_unexpected_status.next':
    'Versuche es später erneut.',
  'error.prices_response_too_large.message':
    'Die Antwort von EODHD ist zu groß.',
  'error.prices_response_too_large.next':
    'Versuche es später erneut.',
  'error.prices_invalid_response.message':
    'Die Antwort von EODHD hat nicht die erwartete Form.',
  'error.prices_invalid_response.next':
    'Versuche es später erneut.',
  'error.local_model_disabled.message':
    'Die Vorschläge des Sprachmodells sind ausgeschaltet.',
  'error.local_model_disabled.next':
    'Schalte sie in den Einstellungen ein.',
  'error.local_model_too_many_categories.message':
    'Es gibt zu viele Kategorien für eine Frage an das Sprachmodell.',
  'error.local_model_too_many_categories.next':
    'Führe Kategorien zusammen und versuche es erneut.',
  'error.local_model_failed.message':
    'Bei den Vorschlägen ist ein unerwarteter Fehler aufgetreten.',
  'error.local_model_failed.next':
    'Versuche es erneut. Vorhandene Vorschläge bleiben erhalten.',
  'error.local_model_unreachable.message':
    'Ollama ist auf diesem Computer nicht erreichbar.',
  'error.local_model_unreachable.next':
    'Starte es im Terminal mit „ollama serve“ und versuche es erneut.',
  'error.local_model_timeout.message':
    'Das Sprachmodell hat nicht rechtzeitig geantwortet.',
  'error.local_model_timeout.next':
    'Versuche es erneut, wenn der Computer weniger ausgelastet ist, oder wähle ein kleineres Modell.',
  'error.local_model_not_installed.message':
    'Das eingestellte Modell ist in Ollama nicht installiert.',
  'error.local_model_not_installed.next':
    'Lade es mit „ollama pull“ und dem Namen des Modells oder ändere den Namen in den Einstellungen.',
  'error.local_model_not_local.message':
    'Dieses Modell läuft nicht auf deinem Computer, sondern in der Cloud.',
  'error.local_model_not_local.next':
    'Es wurden keine Umsätze übertragen. Wähle in den Einstellungen ein lokales Modell.',
  'error.local_model_unexpected_status.message':
    'Ollama meldet einen Fehler.',
  'error.local_model_unexpected_status.next':
    'Prüfe, ob genug Arbeitsspeicher frei ist, und versuche es erneut.',
  'error.local_model_invalid_response.message':
    'Die Antwort des Sprachmodells ist nicht verwertbar.',
  'error.local_model_invalid_response.next':
    'Versuche es erneut oder wähle ein anderes Modell.',
  'error.suggestion_not_found.message':
    'Diesen Vorschlag gibt es nicht mehr.',
  'error.suggestion_not_found.next':
    'Lade die Seite neu.',
  'error.document_not_found.message':
    'Paperless kennt kein Dokument mit dieser Nummer.',
  'error.document_not_found.next':
    'Prüfe die Nummer in der Adresse des Dokuments in Paperless. Der Paperless-Benutzer der App muss das Dokument sehen dürfen.',
  'error.document_link_not_found.message':
    'Diese Verknüpfung gibt es nicht mehr.',
  'error.document_link_not_found.next': 'Lade die Seite neu.',
  'error.document_already_linked.message':
    'Dieses Dokument ist hier schon verknüpft.',
  'error.document_already_linked.next': 'Wähle ein anderes Dokument.',
  'error.invalid_document_target.message':
    'Die Verknüpfung braucht genau ein Ziel.',
  'error.invalid_document_target.next': 'Lade die Seite neu.',

  'documents.heading': 'Dokumente',
  'documents.loading': 'Dokumente werden geladen …',
  'documents.loadFailed': 'Die Dokumente konnten nicht geladen werden',
  'documents.none': 'Keine Dokumente verknüpft.',
  'documents.untitled': 'Dokument {id}',
  'documents.number': 'Nr. {id}',
  'documents.kind': 'Art',
  'documents.kind.receipt': 'Beleg',
  'documents.kind.contract': 'Vertrag',
  'documents.kind.other': 'Sonstiges',
  'documents.missing': 'Fehlt in Paperless',
  'documents.open': 'In Paperless öffnen',
  'documents.open.label': '{name} in Paperless öffnen',
  'documents.unlink': 'Entfernen',
  'documents.unlink.label': 'Verknüpfung mit {name} entfernen',
  'documents.id': 'Dokument-Nummer',
  'documents.id.hint': 'Steht in Paperless in der Adresse des Dokuments.',
  'documents.link': 'Verknüpfen',
  'documents.failed': 'Die Verknüpfung konnte nicht geändert werden',
  'documents.off':
    'Die Verbindung zu Paperless ist ausgeschaltet. Gespeicherte Verknüpfungen werden mit ihren gespeicherten Angaben gezeigt; neue lassen sich erst nach dem Einschalten in den Einstellungen anlegen.',
  'documents.snapshot':
    'Die Dokumente werden mit den Angaben gezeigt, die beim Verknüpfen gespeichert wurden.',
  'documents.toggle': 'Dokumente ({count})',
  'documents.toggle.label': 'Dokumente von {name}',
  'suggestions.heading': 'Vorgeschlagene Belege',
  'suggestions.loading': 'Paperless wird nach Belegen durchsucht …',
  'suggestions.loadFailed': 'Die Vorschläge konnten nicht geladen werden',
  'suggestions.failed': 'Der Vorschlag konnte nicht übernommen werden',
  'suggestions.hint':
    'Diese Dokumente könnten zur Buchung gehören. Nichts wird von selbst verknüpft: Entscheide bei jedem Vorschlag.',
  'suggestions.none':
    'Paperless hat in {days} Tagen um das Datum kein passendes Dokument.',
  'suggestions.noDate':
    'Die Buchung hat noch kein Datum, deshalb gibt es keine Vorschläge.',
  'suggestions.off':
    'Ohne Verbindung zu Paperless gibt es keine Belegvorschläge. Alles andere funktioniert wie gewohnt; die Verbindung lässt sich in den Einstellungen einschalten.',
  'suggestions.unavailable': 'Deshalb gibt es gerade keine Belegvorschläge.',
  'suggestions.level.amount_counterparty_date': 'Betrag, Name und Datum',
  'suggestions.level.amount_date': 'Betrag und Datum',
  'suggestions.level.possible': 'Möglich',
  'suggestions.criteria': 'Passt: {list}',
  'suggestions.criterion.amount': 'Betrag',
  'suggestions.criterion.amount_english': 'Betrag in englischer Schreibweise',
  'suggestions.criterion.original_amount': 'Betrag in Fremdwährung',
  'suggestions.criterion.correspondent': 'Korrespondent',
  'suggestions.criterion.remembered': 'Korrespondent aus früherer Verknüpfung',
  'suggestions.criterion.name_in_text': 'Name im Dokument',
  'suggestions.criterion.date': 'Datum',
  'suggestions.passage': 'Textstelle im Dokument',
  'suggestions.linkedElsewhere':
    'Schon mit anderen Einträgen verknüpft: {count}.',
  'suggestions.link': 'Als Beleg verknüpfen',
  'suggestions.link.label': '{name} als Beleg verknüpfen',
  'suggestions.reject': 'Passt nicht',
  'suggestions.reject.label': '{name} passt nicht',

  'suggestionSettings.heading': 'Belegvorschläge',
  'suggestionSettings.description':
    'Zu einer Buchung schlägt die App Dokumente aus Paperless vor. Schließe Dokumente aus, die alle Beträge enthalten, zum Beispiel Kontoauszüge, sonst stehen sie immer oben.',
  'suggestionSettings.loadFailed':
    'Die Einstellungen für Belegvorschläge konnten nicht geladen werden',
  'suggestionSettings.form': 'Belegvorschläge',
  'suggestionSettings.choicesLoading': 'Tags und Dokumenttypen werden geladen',
  'suggestionSettings.choicesFailed':
    'Tags und Dokumenttypen lassen sich nur mit Verbindung zu Paperless auswählen',
  'suggestionSettings.tags': 'Diese Tags ausschließen',
  'suggestionSettings.documentTypes': 'Diese Dokumenttypen ausschließen',
  'suggestionSettings.noChoices': 'Keine vorhanden.',
  'suggestionSettings.unknown': 'Nr. {id} (in Paperless nicht gefunden)',
  'suggestionSettings.window': 'Tage um das Datum',
  'suggestionSettings.window.hint':
    'Dokumente so viele Tage vor oder nach dem Kauf- oder Buchungsdatum, 1 bis {max}.',
  'suggestionSettings.yearlyWindow': 'Tage bei jährlichen Zahlungen',
  'suggestionSettings.yearlyWindow.hint':
    'Für Zahlungen einer jährlichen Serie; Jahresrechnungen kommen oft Wochen vorher.',
  'suggestionSettings.save': 'Vorschläge speichern',
  'suggestionSettings.saved': 'Die Einstellungen für Belegvorschläge wurden gespeichert.',
  'suggestionSettings.saveFailed':
    'Die Einstellungen für Belegvorschläge konnten nicht gespeichert werden',
  'contractDocumentSettings.heading': 'Vertragsdokumente',
  'contractDocumentSettings.description':
    'Wähle die Tags und Dokumenttypen, die in Paperless Verträge kennzeichnen, zum Beispiel „Vertrag“ oder „Police“. Die Suche nach Vertragsdokumenten zeigt dann nur Dokumente mit einem davon. Ohne Auswahl kommt jedes Dokument in Frage. Bei den Belegvorschlägen ausgeschlossene Dokumente bleiben auch hier außen vor.',
  'contractDocumentSettings.loadFailed':
    'Die Einstellungen für Vertragsdokumente konnten nicht geladen werden',
  'contractDocumentSettings.form': 'Vertragsdokumente',
  'contractDocumentSettings.tags': 'Dokumente mit diesen Tags',
  'contractDocumentSettings.documentTypes': 'Dokumente dieser Dokumenttypen',
  'contractDocumentSettings.save': 'Auswahl speichern',
  'contractDocumentSettings.saved':
    'Die Auswahl für Vertragsdokumente wurde gespeichert.',
  'contractDocumentSettings.saveFailed':
    'Die Auswahl für Vertragsdokumente konnte nicht gespeichert werden',
  'contractSuggestions.heading': 'Mögliche Vertragsdokumente',
  'contractSuggestions.loading':
    'Paperless wird nach Vertragsdokumenten durchsucht …',
  'contractSuggestions.loadFailed':
    'Die Vorschläge konnten nicht geladen werden',
  'contractSuggestions.failed': 'Das Dokument konnte nicht verknüpft werden',
  'contractSuggestions.hint':
    'Diese Dokumente nennen den Anbieter oder den Vertrag. Nichts wird von selbst verknüpft.',
  'contractSuggestions.none':
    'Paperless hat kein Dokument, das den Anbieter oder den Vertrag nennt.',
  'contractSuggestions.off':
    'Die Verbindung zu Paperless ist ausgeschaltet, deshalb gibt es keine Vorschläge. Der Vertrag lässt sich trotzdem vollständig von Hand pflegen.',
  'contractSuggestions.unavailable':
    'Deshalb gibt es gerade keine Vorschläge; der Vertrag lässt sich trotzdem von Hand pflegen.',
  'contractSuggestions.criterion.correspondent': 'Korrespondent',
  'contractSuggestions.criterion.name_in_title': 'Name im Titel',
  'contractSuggestions.criterion.name_in_text': 'Name im Dokument',
  'contractSuggestions.criterion.contract_document':
    'Tag oder Dokumenttyp für Verträge',
  'contractSuggestions.link': 'Als Vertragsdokument verknüpfen',
  'contractSuggestions.link.label': '{name} als Vertragsdokument verknüpfen',
  'documentFields.open': 'Werte übernehmen',
  'documentFields.open.label': 'Werte aus {name} übernehmen',
  'documentFields.heading': 'Werte aus {name}',
  'documentFields.loading': 'Das Dokument wird gelesen …',
  'documentFields.loadFailed': 'Das Dokument konnte nicht gelesen werden',
  'documentFields.hint':
    'Diese Werte stehen im Dokument, jeweils mit der Textstelle. Nur die angehakten werden in den Vertrag übernommen. Prüfe sie, bevor du sie speicherst.',
  'documentFields.nothing':
    'Das Dokument nennt keinen Wert, der nicht schon im Vertrag steht.',
  'documentFields.found': 'Gefundene Werte',
  'documentFields.take': '{field}: {value}',
  'documentFields.overwrites': 'Ersetzt den eingetragenen Wert {current}.',
  'documentFields.already': 'Schon so eingetragen: {fields}.',
  'documentFields.unclear': 'Nicht eindeutig gefundene Werte',
  'documentFields.status.missing': '{field}: nicht gefunden',
  'documentFields.status.ambiguous':
    '{field}: mehrdeutig, das Dokument nennt verschiedene Werte',
  'documentFields.status.found': '{field}: gefunden',
  'documentFields.field.contract_number': 'Vertragsnummer',
  'documentFields.field.start_date': 'Vertragsbeginn',
  'documentFields.field.end_date': 'Eigenes Vertragsende',
  'documentFields.field.minimum_term': 'Mindestlaufzeit',
  'documentFields.field.renewal': 'Nach der Mindestlaufzeit',
  'documentFields.field.notice_period': 'Kündigungsfrist',
  'documentFields.field.price': 'Preis',
  'documentFields.field.payment_interval': 'Zahlweise',
  'documentFields.save': 'Ausgewählte übernehmen',
  'documentFields.saveFailed': 'Die Werte konnten nicht übernommen werden',
  'documentFields.cancel': 'Abbrechen',
  'nav.proof': 'Ohne Beleg',
  'category.proof': 'Braucht Beleg',
  'category.proof.marked': 'braucht Beleg',
  'error.proof_exemption_not_found.message':
    'Dieser Umsatz ist nicht als „kein Beleg nötig“ markiert.',
  'error.proof_exemption_not_found.next': 'Lade die Seite neu.',
  'error.not_a_gap.message':
    'Für diese Tage wurde schon etwas importiert oder bestätigt.',
  'error.not_a_gap.next': 'Lade die Seite neu.',
  'error.nothing_covered.message':
    'Für dieses Konto wurden noch keine Buchungen importiert.',
  'error.nothing_covered.next': 'Importiere zuerst eine Datei.',
  'error.already_covered.message': 'Dieser Tag ist schon abgedeckt.',
  'error.already_covered.next': 'Wähle einen späteren Tag.',
  'error.day_not_over.message': 'Dieser Tag ist noch nicht vorbei.',
  'error.day_not_over.next': 'Wähle spätestens den gestrigen Tag.',
  'error.empty_period_not_found.message':
    'Diese Bestätigung gibt es nicht mehr.',
  'error.empty_period_not_found.next': 'Lade die Seite neu.',
  'error.account_type_locked.message':
    'Diese Art passt nicht zu den Umsätzen, die das Konto schon hat.',
  'error.account_type_locked.next':
    'Wähle Girokonto, Tagesgeldkonto, Verrechnungskonto oder Bausparvertrag, oder lösche das Konto und lege es neu an.',
  'error.account_changed.message':
    'Das Konto hat sich geändert, seit die Folgen angezeigt wurden.',
  'error.account_changed.next':
    'Prüfe die neuen Folgen und bestätige noch einmal.',
  'error.backup_folder_required.message': 'Es ist kein Ordner angegeben.',
  'error.backup_folder_required.next': 'Gib den Ordner für die Sicherungen an.',
  'error.backup_folder_not_absolute.message':
    'Der Ordner muss als vollständiger Pfad angegeben sein.',
  'error.backup_folder_not_absolute.next': 'Beginne den Pfad mit /.',
  'error.backup_folder_missing.message': 'Den Ordner gibt es nicht.',
  'error.backup_folder_missing.next':
    'Lege ihn an oder binde das Laufwerk ein.',
  'error.backup_folder_not_writable.message':
    'In den Ordner darf die App nicht schreiben.',
  'error.backup_folder_not_writable.next':
    'Prüfe die Rechte des Ordners oder wähle einen anderen.',
  'error.backup_folder_in_repository.message':
    'Der Ordner liegt im Repository der App.',
  'error.backup_folder_in_repository.next':
    'Wähle einen Ordner außerhalb, damit keine Sicherung veröffentlicht wird.',
  'error.backup_passphrase_required.message': 'Es fehlt eine Passphrase.',
  'error.backup_passphrase_required.next':
    'Gib eine Passphrase ein und speichere noch einmal.',
  'error.backup_disk_full.message': 'Auf dem Laufwerk ist kein Platz mehr.',
  'error.backup_disk_full.next':
    'Schaffe Platz oder bewahre weniger Sicherungen auf.',
  'error.backup_write_failed.message':
    'Die Sicherung ließ sich nicht schreiben.',
  'error.backup_write_failed.next': 'Prüfe den Ordner und das Laufwerk.',
  'error.backup_check_failed.message':
    'Die geschriebene Sicherung hat die Prüfung nicht bestanden und wurde verworfen.',
  'error.backup_check_failed.next':
    'Prüfe das Laufwerk und sichere noch einmal.',
  'proof.heading': 'Umsätze ohne Beleg',
  'proof.description':
    'Gebuchte Ausgaben aus Kategorien, die einen Beleg brauchen, ohne verknüpftes Dokument. Umbuchungen und vorgemerkte Umsätze zählen nicht. Die Liste nutzt nur die gespeicherten Verknüpfungen und funktioniert auch ohne Paperless.',
  'proof.none_marked':
    'Noch keine Kategorie braucht einen Beleg. Markiere sie unter Kategorien mit „Braucht Beleg“, zum Beispiel Versicherungen, Reparaturen oder Spenden.',
  'proof.filters': 'Filter für Umsätze ohne Beleg',
  'proof.filter.category': 'Kategorie',
  'proof.filter.category.marked': 'Alle, die einen Beleg brauchen',
  'proof.filter.account': 'Konto',
  'proof.filter.account.all': 'Alle Konten',
  'proof.filter.from': 'Gebucht ab',
  'proof.filter.to': 'Gebucht bis',
  'proof.filter.min': 'Mindestbetrag',
  'proof.filter.min.hint': 'In der Währung des Umsatzes; leer: Standard',
  'proof.filter.min.invalid': 'Ein Betrag wie 50 oder 49,99',
  'proof.filter.min.save': 'Mindestbetrag als Standard speichern',
  'proof.filter.income': 'Auch Einnahmen, zum Beispiel Erstattungen',
  'proof.filter.apply': 'Anwenden',
  'proof.settings.saved': 'Der Mindestbetrag wurde als Standard gespeichert.',
  'proof.settings.failed': 'Der Mindestbetrag konnte nicht gespeichert werden',
  'proof.transactions.heading': 'Umsätze',
  'proof.loading': 'Wird geladen …',
  'proof.failed': 'Umsätze ohne Beleg konnten nicht geladen werden',
  'proof.count': 'Ohne Beleg ab {min}: {count}',
  'proof.empty': 'Hier fehlt kein Beleg.',
  'proof.counterparty.none': 'Ohne Gegenpartei',
  'proof.column.date': 'Buchung',
  'proof.column.counterparty': 'Gegenpartei',
  'proof.column.category': 'Kategorie',
  'proof.column.amount': 'Betrag',
  'proof.column.actions': 'Aktionen',
  'proof.find': 'Belege suchen',
  'proof.find.label': 'Belege für {name} suchen',
  'proof.exempt': 'Kein Beleg nötig',
  'proof.exempt.label': 'Für {name} ist kein Beleg nötig',
  'proof.exempt.title': 'Kein Beleg nötig',
  'proof.exempt.explain':
    'Der Umsatz verschwindet aus der Liste der Umsätze ohne Beleg. Du kannst das in seinen Details rückgängig machen.',
  'proof.exempt.reason': 'Kurze Begründung',
  'proof.exempt.save': 'Markieren',
  'proof.exempt.undo': 'Doch einen Beleg verlangen',
  'proof.exempt.failed': 'Die Markierung konnte nicht geändert werden',
  'proof.detail.label': 'Beleg',
  'proof.detail.needed':
    'Ein Beleg wird erwartet, wenn die Kategorie einen braucht.',
  'proof.detail.exempt': 'Kein Beleg nötig: {reason} (markiert am {date})',
  'proof.obligations.heading': 'Verträge und Abos ohne Vertragsdokument',
  'proof.obligations.description':
    'Laufende Verträge und bestätigte, aktive Abos ohne verknüpftes Vertragsdokument. Ein Abo, das einen Vertrag bezahlt, steht beim Vertrag; ein Vertragsdokument an einem von beiden genügt.',
  'proof.obligations.failed':
    'Verträge und Abos ohne Vertragsdokument konnten nicht geladen werden',
  'proof.obligations.contracts': 'Verträge',
  'proof.obligations.contracts.empty': 'Jeder laufende Vertrag hat ein Vertragsdokument.',
  'proof.obligations.series': 'Abos und Daueraufträge',
  'proof.obligations.series.empty': 'Jedes aktive Abo hat ein Vertragsdokument.',
  'proof.obligations.series.unnamed': 'Abo ohne Namen',
  'proof.obligations.series_count': 'bezahlende Abos: {count}',
  'proof.obligations.documents': 'Dokumente',
  'proof.obligations.documents.label': 'Dokumente von {name}',
} as const
