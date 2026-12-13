@module2
Feature: US 2.42 Upload an exported WhatsApp chat
  As an Administrador, I want to upload an exported WhatsApp chat so that past prices feed the
  price estimator.

  The acceptance system has no AI on purpose, so reading the prices of a chat is checked by people
  in the alpha session and by the backend tests (parser, anonymizer, extractor with a simulated
  model).

  @manual
  Scenario: 2.42.1 A .txt, an iPhone .zip or its .md conversion up to 5 MB is accepted
    When the Administrador uploads a chat
    Then the system accepts it

  @manual
  Scenario: 2.42.2 The AI extracts product text, quantity, unit price and date
    When the chat was uploaded
    Then the import lists the candidate prices

  Scenario: 2.42.3 Each import shows its processing status
    Given the Administrador is signed in
    When they open the menu "Historial de precios"
    Then the row of "chat-sintetico.txt" shows "Lista para revisión"

  @manual
  Scenario: 2.42.4 A failed extraction says why and creates no samples
    Given the extraction fails
    Then the import says "Falló" with the reason

  @manual
  Scenario: 2.42.5 The file is never stored and personal data is removed before the AI
    When the chat was uploaded
    Then only anonymized fragments reach the AI

  Scenario: 2.42.6 An Operador cannot import chats
    Given the Operador is signed in
    When they open "/historial-precios"
    Then the system denies it with the message "No tiene permisos para realizar esta acción"

  @manual
  Scenario: 2.42.7 Ambiguous dates ask for the order of day and month
    When the dates of the chat could be day/month or month/day
    Then the screen asks which order they use

  @manual
  Scenario: 2.42.8 The same file cannot be imported twice
    When the Administrador uploads a chat already imported
    Then the system refuses it
