import type { DashboardData, DayForecast, Inventory, Suggestion } from '../types/dashboard';

const TIMEOUT_MS = 8_000;
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '')
  || 'http://localhost:8000';

async function request(path: string, signal: AbortSignal): Promise<unknown> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      signal,
      headers: { Accept: 'application/json' },
    });
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') throw error;
    throw new Error(`Không kết nối được API tại ${path}. Kiểm tra backend và API base URL.`);
  }

  if (!response.ok) throw new Error(`API trả về HTTP ${response.status} tại ${path}`);
  try {
    return await response.json();
  } catch {
    throw new Error(`Phản hồi API tại ${path} không phải JSON hợp lệ`);
  }
}

function records(value: unknown, acceptedFields: string[]): Record<string, unknown>[] {
  if (Array.isArray(value)) {
    if (!value.every((row) => row !== null && typeof row === 'object' && !Array.isArray(row))) {
      throw new Error('Cấu trúc phản hồi API không hợp lệ: danh sách phải chứa các bản ghi.');
    }
    return value as Record<string, unknown>[];
  }

  if (!value || typeof value !== 'object') {
    throw new Error('Cấu trúc phản hồi API không hợp lệ: cần một bản ghi hoặc danh sách bản ghi.');
  }

  const object = value as Record<string, unknown>;
  const wrappedRows = Object.values(object).find(Array.isArray);
  if (wrappedRows) return records(wrappedRows, acceptedFields);
  const wrappedRecord = Object.values(object).find((entry) => entry !== null
    && typeof entry === 'object'
    && !Array.isArray(entry)
    && acceptedFields.some((field) => field in (entry as Record<string, unknown>)));
  if (wrappedRecord) return records(wrappedRecord, acceptedFields);
  if (acceptedFields.some((field) => field in object)) return [object];
  throw new Error('Cấu trúc phản hồi API không hợp lệ: không tìm thấy bản ghi dữ liệu.');
}

function numberField(row: Record<string, unknown>, keys: string[]): number | undefined {
  for (const key of keys) {
    const value = row[key];
    if (typeof value === 'number' && Number.isFinite(value)) return value;
    if (typeof value === 'string' && value.trim() && Number.isFinite(Number(value))) return Number(value);
  }
  return undefined;
}

function textField(row: Record<string, unknown>, keys: string[]): string | undefined {
  for (const key of keys) {
    if (typeof row[key] === 'string' && row[key]) return row[key] as string;
  }
  return undefined;
}

function unwrapObject(value: unknown, acceptedFields: string[]): Record<string, unknown> | undefined {
  const row = records(value, acceptedFields)[0];
  return row;
}

export async function fetchDashboard(itemId: number): Promise<DashboardData> {
  if (!Number.isInteger(itemId) || itemId <= 0) throw new Error('Mã mặt hàng phải là số nguyên dương.');

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);

  try {
    const query = `item=${encodeURIComponent(itemId)}`;
    const [forecastResponse, inventoryResponse, suggestionResponse] = await Promise.all([
      request(`/forecast?${query}&days=7`, controller.signal),
      request('/inventory', controller.signal),
      request(`/order-suggestion?${query}`, controller.signal),
    ]);

    const forecastFields = ['forecast_date', 'date', 'predicted_sales', 'forecast'];
    const forecastRows = records(forecastResponse, forecastFields).filter((row) => {
      const rowItemId = numberField(row, ['item_id', 'item']);
      return rowItemId === undefined || rowItemId === itemId;
    });
    const forecast: DayForecast[] = forecastRows.map((row) => {
      const date = textField(row, ['forecast_date', 'date']);
      const predicted = numberField(row, ['predicted_sales', 'forecast', 'predicted_demand']);
      if (!date || !Number.isFinite(Date.parse(date)) || predicted === undefined || predicted < 0) {
        throw new Error('Dữ liệu dự báo thiếu ngày hợp lệ hoặc số lượng không âm.');
      }
      return {
        date,
        forecast: predicted,
        model: textField(row, ['model', 'model_version']) || 'Model API',
      };
    }).sort((left, right) => left.date.localeCompare(right.date));

    if (forecast.length !== 7 || new Set(forecast.map((day) => day.date)).size !== 7) {
      throw new Error(`API cần trả đúng 7 ngày dự báo không trùng; nhận được ${forecast.length} dòng hợp lệ.`);
    }

    const inventoryRows = records(inventoryResponse, ['item_id', 'item', 'on_hand', 'quantity', 'stock']);
    const matchingInventory = inventoryRows.find((row) => numberField(row, ['item_id', 'item']) === itemId);
    const inventoryRow = matchingInventory ?? (inventoryRows.length === 1 ? inventoryRows[0] : undefined);
    if (!inventoryRow) throw new Error(`API không trả tồn kho cho mặt hàng ${itemId}.`);

    const onHand = numberField(inventoryRow, ['on_hand', 'quantity', 'stock']);
    if (onHand === undefined || onHand < 0) throw new Error('Tồn kho API thiếu hoặc không hợp lệ.');

    const suggestionRow = unwrapObject(suggestionResponse, ['order_qty', 'suggested_qty', 'quantity']);
    const orderQuantity = suggestionRow && numberField(suggestionRow, ['order_qty', 'suggested_qty', 'quantity']);
    if (!suggestionRow || orderQuantity === undefined || orderQuantity < 0) {
      throw new Error('Số lượng đề xuất API thiếu hoặc không hợp lệ.');
    }

    const asOfDate = textField(inventoryRow, ['as_of_date', 'date'])
      || textField(forecastRows[0] || {}, ['as_of_date', 'origin_date'])
      || new Date().toISOString().slice(0, 10);
    const inventory: Inventory = {
      item_id: itemId,
      on_hand: onHand,
      as_of_date: asOfDate,
      source: 'api',
    };
    const suggestion: Suggestion = {
      item_id: itemId,
      order_qty: orderQuantity,
      reason: textField(suggestionRow, ['reason']) || 'Đề xuất từ API',
      lead_time_days: numberField(suggestionRow, ['lead_time_days']) ?? 2,
      target_stock: numberField(suggestionRow, ['target_stock']) ?? orderQuantity + onHand,
    };

    return {
      itemId,
      asOfDate,
      model: forecast[0].model,
      forecast,
      inventory,
      suggestion,
      policies: [],
      source: 'api',
    };
  } catch (error) {
    controller.abort();
    if (error instanceof Error && error.name === 'AbortError') {
      throw new Error(`API không phản hồi trong ${TIMEOUT_MS / 1000} giây. Kiểm tra backend rồi thử lại.`);
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}
