@module2
Feature: US 2.8 Download the quotation as PDF from the assistant
  As a potential customer, I want to download my quotation as a PDF so that I keep the offer at once.

  Background:
    Given a product of the catalog
    And a potential customer requested a quotation for the product

  Scenario: 2.8.1 The PDF details items, prices, total and validity
    When they download the PDF of the quotation
    Then the PDF contains the product, the total and the validity

  Scenario: 2.8.2 The assistant offers to download it
    Then the summary offers "Descargar PDF preliminar"

  Scenario: 2.8.3 Choosing download starts the download
    When they download the PDF of the quotation
    Then a .pdf file is downloaded

  @manual
  Scenario: 2.8.4 If the download fails it can be retried without recalculating
    Given the download fails
    Then the customer can retry it and the quotation is not recalculated
