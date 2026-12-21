import 'package:boq_app/flutter_tools.dart';

void main() {
  print(runFlutterTool('unit_converter', {'value': 500, 'from_unit': 'sqft', 'to_unit': 'sqm'}));
  print(runFlutterTool('area_calculator', {'length_m': 5, 'width_m': 4, 'height_m': 3}));
  print(runFlutterTool('boq_sheet', {'action': 'add', 'description': 'Flooring', 'quantity': 20, 'unit': 'sqm', 'rate': 650}));
  print(runFlutterTool('boq_sheet', {'action': 'show'}));
}