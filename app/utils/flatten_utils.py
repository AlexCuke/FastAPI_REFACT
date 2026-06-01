import json
from typing import Dict, Any, List

def flatten_dict(obj: Any, parent_key: str = '', sep: str = '.') -> Dict[str, str]:
    items = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            new_key = f"{parent_key}{sep}{k}" if parent_key else k
            if isinstance(v, dict):
                items.update(flatten_dict(v, new_key, sep=sep))
            elif isinstance(v, list):
                items[new_key] = json.dumps(v, ensure_ascii=False)
            else:
                items[new_key] = str(v) if v is not None else ''
    else:
        items[parent_key] = str(obj) if obj is not None else ''
    return items

def extract_base_parts(obj: Dict) -> Dict:
    base = {}
    if 'entityId' in obj:
        base['entityId'] = obj['entityId']
    data = obj.get('data')
    if not isinstance(data, dict):
        return base
    for section in ('patientMovement', 'hospitalCard', 'careCase'):
        if section in data and isinstance(data[section], dict):
            base.update(flatten_dict(data[section], section))
    pa = data.get('procedureAssignment')
    if isinstance(pa, dict):
        pa_without_elements = {k: v for k, v in pa.items() if k != 'elements'}
        base.update(flatten_dict(pa_without_elements, 'procedureAssignment'))
    return base

def explode_row(obj: Dict) -> List[Dict]:
    base = extract_base_parts(obj)
    data = obj.get('data')
    if not isinstance(data, dict):
        return [base] if base else []
    pa = data.get('procedureAssignment')
    if not isinstance(pa, dict):
        return [base] if base else []
    elements = pa.get('elements')
    if not isinstance(elements, list) or len(elements) == 0:
        return [base] if base else []
    rows = []
    for elem in elements:
        if isinstance(elem, dict):
            elem_flat = flatten_dict(elem, 'procedureAssignment.elements')
        else:
            elem_flat = {'procedureAssignment.elements': str(elem) if elem is not None else ''}
        row = {**base, **elem_flat}
        rows.append(row)
    return rows
