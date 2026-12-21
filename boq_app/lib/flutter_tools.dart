// The 3 Flutter tools. They run inside the app, on the user's device.

// ===== TOOL 3: Unit Converter =====
const Map<String, double> conversions = {
  'ft->m': 0.3048,
  'm->ft': 3.28084,
  'sqft->sqm': 0.092903,
  'sqm->sqft': 10.7639,
  'cft->cum': 0.0283168,
  'cum->cft': 35.3147,
  'tonne->kg': 1000.0,
  'kg->tonne': 0.001,
};

double round3(double x) => (x * 1000).round() / 1000;

Map<String, dynamic> unitConverter(Map<String, dynamic> args) {
  final double value = (args['value'] as num).toDouble();
  final String from = args['from_unit'];
  final String to = args['to_unit'];

  final factor = conversions['$from->$to'];
  if (factor == null) {
    return {'error': 'Cannot convert $from to $to'};
  }
  return {'input': '$value $from', 'result': round3(value * factor), 'unit': to};
}

// ===== TOOL 4: Area Calculator =====
Map<String, dynamic> areaCalculator(Map<String, dynamic> args) {
  final double length = (args['length_m'] as num).toDouble();
  final double width = (args['width_m'] as num).toDouble();

  final Map<String, dynamic> result = {'floor_area_sqm': round3(length * width)};

  if (args['height_m'] != null) {
    final double height = (args['height_m'] as num).toDouble();
    result['wall_area_sqm'] = round3(2 * (length + width) * height);
  }
  if (args['thickness_m'] != null) {
    final double thickness = (args['thickness_m'] as num).toDouble();
    result['volume_cum'] = round3(length * width * thickness);
  }
  return result;
}

// ===== TOOL 5: BOQ Sheet =====
final List<Map<String, dynamic>> boqItems = [];

Map<String, dynamic> boqSheet(Map<String, dynamic> args) {
  final String action = args['action'];

  if (action == 'add') {
    final double quantity = (args['quantity'] as num).toDouble();
    final double rate = (args['rate'] as num).toDouble();
    final Map<String, dynamic> item = {
      'description': args['description'] ?? 'Item',
      'quantity': quantity,
      'unit': args['unit'] ?? '',
      'rate': rate,
      'amount': (quantity * rate * 100).round() / 100,
    };
    boqItems.add(item);
    return {'added': item, 'item_count': boqItems.length};
  }

  if (action == 'clear') {
    boqItems.clear();
    return {'cleared': true};
  }

  // action == 'show'
  double total = 0;
  for (final item in boqItems) {
    total += item['amount'] as double;
  }
  return {'items': boqItems, 'total_inr': (total * 100).round() / 100};
}

// ===== Pick the right tool by name =====
Map<String, dynamic> runFlutterTool(String name, Map<String, dynamic> args) {
  try {
    switch (name) {
      case 'unit_converter':
        return unitConverter(args);
      case 'area_calculator':
        return areaCalculator(args);
      case 'boq_sheet':
        return boqSheet(args);
      default:
        return {'error': 'Unknown tool $name'};
    }
  } catch (e) {
    return {'error': e.toString()};
  }
}