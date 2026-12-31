# Spec Delta

## MODIFIED Requirements

### Requirement: Empty view is explained
When no object is detected in the live view, the Imaging screen SHALL say so and give the most likely next step: move towards the target if it is predicted outside the field, or check for a cap or obstruction if a bright target is predicted inside.

#### Scenario: Target outside field
- **WHEN** nothing is detected and the target is predicted 12' from the field centre
- **THEN** the screen says the target is outside the field and shows the directions

#### Scenario: Bright target missing
- **WHEN** nothing is detected for 5 seconds although a planet, bright star or the Moon is predicted inside the field
- **THEN** the screen shows "Blocked or cap on?" if the picture is black, and otherwise suggests checking calibration and focus
