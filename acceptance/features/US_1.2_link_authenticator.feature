@module1
Feature: US 1.2 Link an authenticator app with a QR code
  As a system user without a configured authenticator, I want to link an external authenticator app
  using a QR code so that two-step verification is active for my future logins.

  Background:
    Given an active Operador account
    And they entered their email address and password

  Scenario: 1.2.1 The pairing shows a QR code and its secret key, valid 5 minutes
    Then the pairing shows the QR code, the key in text and its validity of 5 minutes

  Scenario: 1.2.2 The right code links the app and activates two-step verification
    When they enter the code of the app they just linked
    Then they are inside the platform
    And the next login asks for the 6-digit code

  Scenario: 1.2.3 A wrong code keeps the pairing pending and allows retrying
    When they enter a wrong pairing code
    Then the message "Código de verificación incorrecto" is shown
    And they can still link the app with the right code

  @manual
  Scenario: 1.2.4 After 5 minutes the pairing expires
    When 5 minutes pass and they enter the code
    Then the message "El tiempo de vinculación ha expirado. Por favor, genere un nuevo código" is shown

  @manual
  Scenario: 1.2.5 An expired pairing can generate a new code
    When the pairing expired and they press "Generar un nuevo código"
    Then a new QR code and key are shown, valid for 5 more minutes

  Scenario: 1.2.6 An account already linked cannot start a new pairing
    Given the account has already linked its authenticator app
    Then the system refuses to start a new pairing for the account
