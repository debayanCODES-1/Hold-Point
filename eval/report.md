# Hold Point fixture evaluation

Matched both verdict and reason on 30 of 30 staged cases.

| Metric | Result |
| --- | ---: |
| Mismatch precision | 100.0% |
| Mismatch recall | 100.0% |
| Abstention on deliberately unverifiable cases | 100.0% |
| Provenance coverage | 100.0% |
| Median local HTTP time to verdict | 19.1 ms |

| Case | Expected verdict and reason | Observed verdict and reason |
| --- | --- | --- |
| CH-04 on L3 | STOP / LOCATION_MISMATCH | STOP / LOCATION_MISMATCH |
| CH-04 on L4 | GO / EQUIPMENT_MATCH | GO / EQUIPMENT_MATCH |
| CH-03 on L3 | GO / EQUIPMENT_MATCH | GO / EQUIPMENT_MATCH |
| CH-03 on L4 | STOP / LOCATION_MISMATCH | STOP / LOCATION_MISMATCH |
| CH-04 in corridor | STOP / LOCATION_MISMATCH | STOP / LOCATION_MISMATCH |
| Rotated legible plate | GO / EQUIPMENT_MATCH | GO / EQUIPMENT_MATCH |
| Rotated plate wrong floor | STOP / LOCATION_MISMATCH | STOP / LOCATION_MISMATCH |
| Defocused plate | UNVERIFIABLE / IMAGE_BLURRED | UNVERIFIABLE / IMAGE_BLURRED |
| Specular reflection | UNVERIFIABLE / IMAGE_GLARE | UNVERIFIABLE / IMAGE_GLARE |
| Oblique view | UNVERIFIABLE / IMAGE_QUALITY_UNKNOWN | UNVERIFIABLE / IMAGE_QUALITY_UNKNOWN |
| Low OCR confidence | UNVERIFIABLE / LOW_OCR_CONFIDENCE | UNVERIFIABLE / LOW_OCR_CONFIDENCE |
| Missing anchor | UNVERIFIABLE / NO_ANCHOR | UNVERIFIABLE / NO_ANCHOR |
| Bad checksum | UNVERIFIABLE / NO_ANCHOR | UNVERIFIABLE / NO_ANCHOR |
| Near-identical chillers | UNVERIFIABLE / AMBIGUOUS_MATCH | UNVERIFIABLE / AMBIGUOUS_MATCH |
| Unlisted chiller | UNVERIFIABLE / NO_MATCHING_RECORD | UNVERIFIABLE / NO_MATCHING_RECORD |
| First chiller receipt | GO / DELIVERY_MATCH | GO / DELIVERY_MATCH |
| Second chiller receipt | GO / DELIVERY_MATCH | GO / DELIVERY_MATCH |
| Air handler receipt | GO / DELIVERY_MATCH | GO / DELIVERY_MATCH |
| Two fire dampers short | STOP / QUANTITY_SHORT | STOP / QUANTITY_SHORT |
| Correct actuator count | GO / DELIVERY_MATCH | GO / DELIVERY_MATCH |
| Conduit receipt | GO / DELIVERY_MATCH | GO / DELIVERY_MATCH |
| Incorrect pump model | STOP / MODEL_MISMATCH | STOP / MODEL_MISMATCH |
| Correct pump line | GO / DELIVERY_MATCH | GO / DELIVERY_MATCH |
| Steel pipe bundle | GO / DELIVERY_MATCH | GO / DELIVERY_MATCH |
| Chiller storage | GO / ITEM_LOCATED | GO / ITEM_LOCATED |
| Fire damper storage | GO / ITEM_LOCATED | GO / ITEM_LOCATED |
| Missing pump scan | UNVERIFIABLE / NO_PUTAWAY_RECORD | UNVERIFIABLE / NO_PUTAWAY_RECORD |
| Missing hanger scan | UNVERIFIABLE / NO_PUTAWAY_RECORD | UNVERIFIABLE / NO_PUTAWAY_RECORD |
| Swap to L3 pending revision | UNVERIFIABLE / DECISION_OVERRIDES_RECORD | UNVERIFIABLE / DECISION_OVERRIDES_RECORD |
| Unrelated CH-03 after swap | GO / EQUIPMENT_MATCH | GO / EQUIPMENT_MATCH |
