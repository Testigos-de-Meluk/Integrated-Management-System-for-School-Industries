@module1
Feature: US 1.10 Consult the inventory of backups
  As an Administrador, I want to consult the inventory of backups so that I can check that the
  system backs up the information and follows the retention policy.

  Background:
    Given a backup was generated

  Scenario: 1.10.1 The inventory lists the available backups
    Given the Administrador is signed in
    When they open the menu "Respaldos"
    Then the list shows "{backup.file_name}"

  Scenario: 1.10.2 Each backup shows date and time, size, type and integrity
    Given the Administrador is signed in
    When they open the menu "Respaldos"
    Then the list has the columns "Fecha y hora", "Tamaño", "Tipo" and "Integridad (SHA-256)"
    And the row of "{backup.file_name}" shows "MB"

  Scenario: 1.10.3 Verifying compares the SHA-256 signature and shows the result
    Given the Administrador is signed in
    When they open the menu "Respaldos"
    And they verify the backup
    Then the screen says "verificación exitosa, el respaldo está íntegro"
    And the row of "{backup.file_name}" shows "Íntegro"

  @manual
  Scenario: 1.10.4 Without backups the inventory says so
    Given no backup was generated yet
    Then the inventory says that there are no copies

  Scenario: 1.10.5 An Operador cannot open the backups
    Given the Operador is signed in
    When they open "/respaldos"
    Then the system denies it with the message "No tiene permisos para realizar esta acción"
