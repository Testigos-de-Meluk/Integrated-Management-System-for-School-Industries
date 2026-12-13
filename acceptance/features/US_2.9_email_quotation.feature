@module2
Feature: US 2.9 Receive the quotation by email
  As a potential customer, I want to receive my quotation by email so that I can consult it later.

  Background:
    Given a product of the catalog
    And a potential customer requested a quotation for the product

  Scenario: 2.9.1 The assistant offers to send it by email
    Then the summary offers "Recibir por correo"

  Scenario: 2.9.2 The PDF is sent attached to the email given
    When they ask to receive it by email
    Then the requester receives the quotation by email with the PDF attached

  Scenario: 2.9.3 The assistant confirms where it was sent
    When they ask to receive it by email
    Then the screen says "Enviamos la cotización a"

  @manual
  Scenario: 2.9.4 If the email fails, the assistant says so and offers to retry or download
    Given the email server is down
    Then the customer is told and can retry or download the PDF
