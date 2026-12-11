@module2
Feature: US 2.43 Review the extracted price samples
  As an Administrador, I want to review the extracted price samples so that only correct data is
  used.

  The acceptance system starts with one imported chat, "chat-sintetico.txt", with two samples
  (synthetic texts and prices), because it has no AI to read chats.

  Background:
    Given the Administrador is signed in
    And they open the menu "Historial de precios"
    And they open the import "chat-sintetico.txt"

  Scenario: 2.43.1 The samples start pending review
    Then the sample "Silla universitaria con brazo" is listed as pending review

  Scenario: 2.43.2 Confirming needs an active product; quantity and price can be corrected
    Then "Confirmar" of the sample "Silla universitaria con brazo" stays disabled until a product is chosen
    And the quantity and the unit price of the sample "Silla universitaria con brazo" can be edited

  Scenario: 2.43.3 A sample can be discarded
    When they discard the sample "Mesa trapezoidal para preescolar con bandeja"
    Then the sample "Mesa trapezoidal para preescolar con bandeja" shows "Descartada"

  Scenario: 2.43.4 Only confirmed samples feed the price estimator
    Given a product of the catalog
    When they confirm the sample "Silla universitaria con brazo" with the product
    Then a new quotation of the product is priced "Según historial de WhatsApp"
