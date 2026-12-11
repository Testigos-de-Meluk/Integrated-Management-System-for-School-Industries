@module1
Feature: US 1.27 Weekly report
  As an Administrador, I want a weekly report so that I can follow the business.

  Scenario: 1.27.1 The report shows a Monday-to-Sunday week and earlier weeks can be chosen
    Given the Administrador is signed in
    When they open "/informe-semanal"
    Then the screen says "Semana del"
    And they can go to the previous week

  Scenario: 1.27.2 The report shows quotations by status, approval rate, amount and response time
    Given the Administrador is signed in
    When they open "/informe-semanal"
    Then the report shows "Solicitudes recibidas", "Aprobadas", "Rechazadas", "Tasa de aprobación", "Monto aprobado (IVA incluido)" and "Tiempo promedio de respuesta"

  Scenario: 1.27.3 The report shows the work orders and the most quoted products
    Given the Administrador is signed in
    When they open "/informe-semanal"
    Then the report shows "Generadas", "Exportadas a Odoo", "Despachadas a tiempo", "Despachadas con atraso" and "Anuladas"
    And the report shows the most quoted products

  Scenario: 1.27.4 The report can be downloaded as PDF
    Given the Administrador is signed in
    When they open "/informe-semanal"
    And they download the report
    Then a .pdf file is downloaded

  @manual
  Scenario: 1.27.5 Every Monday at 07:00 the administrators receive the previous week's PDF
    Given it is Monday at 07:00
    Then every active Administrador receives the report of the previous week by email

  Scenario: 1.27.6 An Operador cannot open the weekly report
    Given the Operador is signed in
    When they open "/informe-semanal"
    Then the system denies it with the message "No tiene permisos para realizar esta acción"
