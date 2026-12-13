@module2
Feature: US 2.13 Adjust or enter the dispatch date
  As an Administrador, I want to adjust the suggested dispatch date, or enter it when there is no
  suggestion, so that the agreements with customers are reflected.

  Background:
    Given a quotation requested in the portal
    And the Administrador is signed in

  Scenario: 2.13.1 A date entered by hand is kept as the dispatch date
    When they open the quotation
    And they set the dispatch date in 30 days and save the changes with a reason
    Then the screen says "Ingresada manualmente."

  Scenario: 2.13.2 Without a suggestion, approving needs a date
    When they open the quotation
    And they try to approve it with prices but without a dispatch date
    Then the approval is refused and asks for the dispatch date

  Scenario: 2.13.3 A date before today is refused
    When they open the quotation
    Then the dispatch date field does not accept days before today

  Scenario: 2.13.4 The change of date is recorded in the activity log
    When they open the quotation
    And they set the dispatch date in 30 days and save the changes with a reason
    Then the activity log records the modification with its reason

  Scenario: 2.13.5 An approved quotation cannot change its date
    Given the quotation was approved
    When they open the quotation
    Then the dispatch date cannot be edited
