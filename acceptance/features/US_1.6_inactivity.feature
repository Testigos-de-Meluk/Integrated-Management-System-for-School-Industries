@module1 @manual
Feature: US 1.6 The session closes after 15 minutes of inactivity
  As a system user, I want my session to close automatically after a period of inactivity so that
  another person cannot use my account if I leave my computer unattended.

  These criteria need 15 real minutes; they are checked by people in the alpha session. The rule is
  also covered by the backend tests of the session (inactivity of the session row).

  Scenario: 1.6.1 After 15 minutes without interaction the session closes
    Given the Operador is signed in
    When 15 minutes pass without clicks or scrolling
    Then the session is closed and its tokens are invalid

  Scenario: 1.6.2 The person is told the session expired
    Given the session closed because of inactivity
    Then the message "Su sesión ha caducado por inactividad" is shown on the login screen

  Scenario: 1.6.3 Clicking or scrolling restarts the 15 minutes
    Given the Operador is signed in
    When they click before 15 minutes pass
    Then the session stays open for 15 more minutes

  Scenario: 1.6.4 The old tokens are refused after the inactivity
    Given the session closed because of inactivity
    Then a request with its tokens asks for a new login
