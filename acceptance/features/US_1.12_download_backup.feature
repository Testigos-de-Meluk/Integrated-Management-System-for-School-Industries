@module1
Feature: US 1.12 Download a stored backup
  As an Administrador, I want to download a stored backup so that I can keep it outside the system.

  Background:
    Given a backup was generated

  Scenario: 1.12.1 Choosing download starts the download
    Given the Administrador is signed in
    When they open the menu "Respaldos"
    And they download the backup
    Then the file "{backup.file_name}" is downloaded

  Scenario: 1.12.2 The file is delivered encrypted, exactly as stored
    Given the Administrador is signed in
    When they open the menu "Respaldos"
    And they download the backup
    Then the downloaded file is the encrypted backup, byte for byte

  Scenario: 1.12.3 An Operador cannot download backups
    Given the Operador is signed in
    Then the system refuses that they download the backup, with "No tiene permisos para realizar esta acción"
