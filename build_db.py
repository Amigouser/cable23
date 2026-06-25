# -*- coding: utf-8 -*-
import os
import json
import csv
import io

PATH = os.path.dirname(os.path.abspath(__file__))

MANUFACTURER_MAP = {
    'Таблица': 'КВТ', 'Таблица13': 'КВТ', 'Таблица14': 'КВТ', 'Таблица15': 'КВТ',
    'Таблица1': 'DKC', 'Таблица2': 'DKC', 'Таблица3': 'DKC',
    'Таблица4': 'Промрукав', 'Таблица5': 'Промрукав', 'Таблица6': 'Промрукав',
    'Таблица7': 'iEK', 'Таблица8': 'iEK', 'Таблица9': 'iEK',
    'Таблица10': 'ЗЭТА', 'Таблица11': 'ЗЭТА', 'Таблица12': 'ЗЭТА',
    'Таблица16': 'Металлические', 'Таблица17': 'Металлические', 'Таблица18': 'Металлические',
}

CABLE_TYPE_MAP = {
    'Таблица': 'КВВГнг(А)-LS', 'Таблица1': 'КВВГЭнг(А)-LS', 'Таблица2': 'КВВГнг(А)-LS',
    'Таблица3': 'МКЭШВнг(А)-LS',
    'Таблица4': 'КВВГЭнг(А)-LS', 'Таблица5': 'КВВГнг(А)-LS', 'Таблица6': 'МКЭШВнг(А)-LS',
    'Таблица7': 'КВВГЭнг(А)-LS', 'Таблица8': 'КВВГнг(А)-LS', 'Таблица9': 'МКЭШВнг(А)-LS',
    'Таблица10': 'КВВГЭнг(А)-LS', 'Таблица11': 'КВВГнг(А)-LS', 'Таблица12': 'МКЭШВнг(А)-LS',
    'Таблица13': 'КВВГЭнг(А)-LS', 'Таблица14': 'КВВГнг(А)-LS', 'Таблица15': 'МКЭШВнг(А)-LS',
    'Таблица16': 'КВВГЭнг(А)-LS', 'Таблица17': 'КВВГнг(А)-LS', 'Таблица18': 'МКЭШВнг(А)-LS',
}


def get_manufacturer(table_name):
    return MANUFACTURER_MAP.get(table_name, table_name)


def parse_cross_section(raw):
    raw = raw.replace('?', 'x').replace('\u00d7', 'x').replace('*', 'x')
    raw = raw.replace(',', '.').strip()
    if 'x' in raw:
        parts = raw.split('x')
        if len(parts) == 2:
            return parts[0].strip(), parts[1].strip()
        elif len(parts) == 3:
            return parts[0].strip(), parts[1].strip(), parts[2].strip()
    return '', raw


def read_csv_file(filepath):
    with open(filepath, 'rb') as f:
        raw = f.read()
    text = raw.decode('cp1251', errors='replace')
    reader = csv.reader(io.StringIO(text), delimiter=';', quotechar='"')
    rows = []
    for row in reader:
        rows.append([cell.strip() for cell in row])
    return rows


def parse_pipe_group_fields(rows, start_col, count_fields):
    pipe_types = []
    if len(rows) > 1:
        cell = rows[1][start_col] if start_col < len(rows[1]) else ''
        pipe_types.append(cell)
    if len(rows) > 2:
        headers = []
        for i in range(count_fields):
            idx = start_col + i
            if idx < len(rows[2]):
                headers.append(rows[2][idx])
            else:
                headers.append(f'col_{i}')
        return pipe_types[0] if pipe_types else '', headers
    return '', []


def extract_pipe_type_name(cell):
    cell = cell.strip()
    if not cell:
        return ''
    for prefix in ['МР (', 'М/Р', 'ГФ', 'ТР', 'Трубы']:
        if cell.startswith(prefix) or cell == prefix.rstrip(' ('):
            return cell
    if cell.startswith('М'):
        return cell
    return cell


def process_file(filename):
    table_name = filename.replace('.csv', '')
    filepath = os.path.join(PATH, filename)
    rows = read_csv_file(filepath)

    if len(rows) < 4:
        return []

    mfr = get_manufacturer(table_name)

    # Row 0 = header, Row 1 = pipe group names, Row 2 = pipe sub-headers, Row 3+ = data
    # Detect pipe groups from row 1: find positions of non-empty cells
    pipe_groups = []
    row1 = rows[1] if len(rows) > 1 else []
    row2 = rows[2] if len(rows) > 2 else []

    # Find all non-empty positions in row1 (these are pipe group names)
    group_positions = []
    for i in range(4, len(row1)):
        val = row1[i].strip()
        if val:
            group_positions.append((i, val))

    for gi, (start_col, group_name) in enumerate(group_positions):
        # End of this group is start of next group, or end of row
        if gi + 1 < len(group_positions):
            end_col = group_positions[gi + 1][0]
        else:
            end_col = len(row2) if row2 else len(row1)

        # Collect sub-headers from row2 between start_col and end_col
        sub_cols = []
        for j in range(start_col, min(end_col, len(row2))):
            sub = row2[j].strip()
            if sub:
                sub_cols.append(sub)

        pipe_groups.append({
            'name': group_name,
            'start': start_col,
            'end': end_col,
            'sub_headers': sub_cols
        })

    results = []
    for row_idx in range(3, len(rows)):
        row = rows[row_idx]
        if not row or not row[0].strip():
            continue

        cable_type = row[0].strip()
        raw_cs = row[1].strip() if len(row) > 1 else ''
        outer_d = row[2].strip() if len(row) > 2 else ''
        weight = row[3].strip() if len(row) > 3 else ''

        if not cable_type or not raw_cs:
            continue

        # Parse cross-section
        parts = raw_cs.replace('?', 'x').replace(',', '.').split('x')
        cores = parts[0].strip() if len(parts) > 0 else ''
        cross_section = parts[1].strip() if len(parts) > 1 else ''
        if len(parts) > 2:
            cores = parts[0] + 'x' + parts[1]
            cross_section = parts[2]

        # Parse pipes for each group
        pipes = []
        for pg in pipe_groups:
            pipe_name = pg['name']
            sub_h = pg['sub_headers']
            start = pg['start']
            end = pg['end']

            # Extract values for this group's column range
            vals = []
            for j in range(start, min(end, len(row))):
                vals.append(row[j].strip() if j < len(row) else '')

            # Build pipe record based on available sub-headers
            pipe = {'type': pipe_name}
            header_map = {
                'Номин. диаметр, мм': 'nominal_d',
                'Внутренний диаметр, мм': 'inner_d',
                'Наружный диаметр, мм': 'outer_d',
                'Код': 'code',
                'Вес, кг/м': 'weight_m',
                'Вес, кг/км': 'weight_km',
                'Толщина стенки  труб,  мм': 'wall_thickness',
                'Толщина стенки труб, мм': 'wall_thickness',
            }

            for k, sh in enumerate(sub_h):
                if k < len(vals):
                    key = header_map.get(sh, sh)
                    pipe[key] = vals[k]

            # Only include if there's actual data
            has_data = any(v for k, v in pipe.items() if k != 'type' and v and v != '0' and v != '0,00' and v != '0.00')
            if has_data:
                pipes.append(pipe)

        entry = {
            'cable_type': cable_type,
            'cores': cores,
            'cross_section': cross_section,
            'outer_diameter': outer_d.replace(',', '.'),
            'weight': weight.replace(',', '.'),
            'manufacturer': mfr,
            'source_file': filename,
            'pipes': pipes,
        }
        results.append(entry)

    return results


def main():
    all_data = []
    files = sorted(os.listdir(PATH), key=lambda x: (
        0 if x == 'Таблица.csv' else int(x.replace('Таблица', '').replace('.csv', '')) if x.startswith('Таблица') and x.replace('Таблица', '').replace('.csv', '').isdigit() else 999
    ))

    for f in files:
        if f.endswith('.csv') and f.startswith('Таблица'):
            entries = process_file(f)
            all_data.extend(entries)
            print(f'{f}: {len(entries)} entries')

    # Generate data.js
    js_content = 'const CABLE_DB = ' + json.dumps(all_data, ensure_ascii=False, indent=None) + ';\n'
    js_path = os.path.join(PATH, 'data.js')
    with open(js_path, 'w', encoding='utf-8') as f:
        f.write(js_content)

    # Generate JSON in bd/ folder
    bd_path = os.path.join(PATH, 'bd')
    os.makedirs(bd_path, exist_ok=True)
    json_path = os.path.join(bd_path, 'cables.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)

    print(f'\nTotal: {len(all_data)} entries')
    print(f'  data.js: {os.path.getsize(js_path)} bytes')
    print(f'  bd/cables.json: {os.path.getsize(json_path)} bytes')

    # Summary
    mfrs = {}
    cable_types = {}
    for e in all_data:
        m = e['manufacturer']
        c = e['cable_type']
        mfrs[m] = mfrs.get(m, 0) + 1
        cable_types[c] = cable_types.get(c, 0) + 1
    print('\nBy manufacturer:')
    for k, v in sorted(mfrs.items()):
        print(f'  {k}: {v}')
    print('\nBy cable type:')
    for k, v in sorted(cable_types.items()):
        print(f'  {k}: {v}')


if __name__ == '__main__':
    main()
