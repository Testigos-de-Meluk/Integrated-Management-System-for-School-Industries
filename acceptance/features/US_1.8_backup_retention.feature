@module1 @manual
Feature: US 1.8 Automatic rotation and purge of backups
  As an Administrador, I want the system to rotate and purge backups by a retention policy so that
  the needed history is kept without filling the storage.

  These criteria need days, weeks and months of backups; they are checked in the alpha session and
  by the backend tests of the retention plan (every rule with simulated dates).

  Scenario: 1.8.1 The backups of the last 7 days are kept
    Given there are backups of more than 7 days
    Then every backup of the last 7 days is kept as "Diario"

  Scenario: 1.8.2 One backup per week of the last 4 weeks is kept
    Given there are backups of more than 4 weeks
    Then the last backup of each of the last 4 weeks is kept as "Semanal"

  Scenario: 1.8.3 One backup per month of the last year is kept
    Given there are backups of more than 12 months
    Then the last backup of each of the last 12 months is kept as "Mensual"

  Scenario: 1.8.4 Older backups are purged
    Given a backup outside the retention plan
    When a new backup finishes
    Then the old backup is deleted and the deletion is recorded in the activity log
