// 22 demo questions. Each one should use at least 1 tool.
// expectedTools = the tools we expect the AI to use (it may choose a different valid path).

class DemoQuestion {
  final String question;
  final List<String> expectedTools;
  const DemoQuestion(this.question, this.expectedTools);
}

const List<DemoQuestion> demoQuestions = [
  // ---- Single Flutter tool ----
  DemoQuestion('Convert 1200 sqft to sqm.', ['unit_converter']),
  DemoQuestion('Convert 45 cum of concrete to cft.', ['unit_converter']),
  DemoQuestion('Convert 2.5 tonnes of steel to kg.', ['unit_converter']),
  DemoQuestion('What is the floor area of a 5m x 4m room?', ['area_calculator']),
  DemoQuestion('A room is 5m x 4m with 3m height. What is the wall area for plastering?', ['area_calculator']),

  // ---- Single Python tool ----
  DemoQuestion('How many cement bags, sand and aggregate are needed for 10 cum of M20 (1:1.5:3) concrete?', ['quantity_estimator']),
  DemoQuestion('How much material is needed for 8 cum of 1:2:4 concrete?', ['quantity_estimator']),
  DemoQuestion('What is the cost of 50 cement bags and 3 cum of sand?', ['cost_calculator']),
  DemoQuestion('What is the cost of 500 kg of steel and 2000 bricks?', ['cost_calculator']),

  // ---- Python + Python ----
  DemoQuestion('What is the total material cost for 10 cum of M20 concrete?', ['quantity_estimator', 'cost_calculator']),
  DemoQuestion('Compare the material cost of 20 cum of concrete in 1:2:4 vs 1:1.5:3.', ['quantity_estimator', 'cost_calculator']),

  // ---- Flutter + Flutter ----
  DemoQuestion('A room is 12 ft x 10 ft. What is its floor area in sqm?', ['unit_converter', 'area_calculator']),
  DemoQuestion('My plot is 1500 sqft. Convert it to sqm, and tell me the floor area of a 10m x 8m building on it.', ['unit_converter', 'area_calculator']),

  // ---- Flutter + Python ----
  DemoQuestion('I need to pour 300 cft of 1:2:4 concrete. How many cement bags do I need?', ['unit_converter', 'quantity_estimator']),
  DemoQuestion('Find the volume of a footing 3m x 1.5m x 0.6m and the cement bags needed for M20.', ['area_calculator', 'quantity_estimator']),
  DemoQuestion('A slab is 6m x 5m x 0.15m. Find its volume and the material cost for M20 concrete.', ['area_calculator', 'quantity_estimator', 'cost_calculator']),

  // ---- BOQ sheet (order matters: clear first, show last) ----
  DemoQuestion('Clear my BOQ sheet.', ['boq_sheet']),
  DemoQuestion("Add 'PCC 1:4:8' 3.5 cum at Rs 5200 per cum to my BOQ.", ['boq_sheet']),
  DemoQuestion("Add 'Brickwork' 12 cum at Rs 6500 per cum and 'Plastering' 120 sqm at Rs 280 per sqm to my BOQ.", ['boq_sheet']),
  DemoQuestion('A hall is 8m x 6m. Add vitrified flooring for its floor area at Rs 650 per sqm to my BOQ.', ['area_calculator', 'boq_sheet']),
  DemoQuestion("Find the material cost of a 4m x 3m x 0.12m slab in M20 and add it to my BOQ as 'Roof slab materials', quantity 1, unit 'lot', at that total cost.", ['area_calculator', 'quantity_estimator', 'cost_calculator', 'boq_sheet']),
  DemoQuestion('Show my BOQ with the total amount.', ['boq_sheet']),
];