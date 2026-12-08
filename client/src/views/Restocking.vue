<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card budget-card">
        <div class="budget-row">
          <label for="budget-slider" class="budget-label">{{ t('restocking.budget') }}</label>
          <span class="budget-value">{{ money(budget) }}</span>
        </div>
        <input
          id="budget-slider"
          v-model.number="budget"
          type="range"
          class="budget-slider"
          min="0"
          :max="maxBudget"
          :step="BUDGET_STEP"
          :style="{ '--fill': fillPercent + '%' }"
        />
        <div class="budget-scale">
          <span>{{ money(0) }}</span>
          <span>{{ money(maxBudget) }}</span>
        </div>
        <p class="budget-hint">{{ t('restocking.budgetHint') }}</p>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.itemsSelected') }}</div>
          <div class="stat-value">{{ plan.items.length }} / {{ plan.candidate_count }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.totalCost') }}</div>
          <div class="stat-value">{{ money(plan.total_cost) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ money(plan.remaining) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.leadTime') }}</div>
          <div class="stat-value">{{ leadTime ? t('restocking.leadTimeDays', { days: leadTime }) : '-' }}</div>
        </div>
      </div>

      <div v-if="placedOrder" class="success-banner" role="status">
        <span>{{ t('restocking.placed', { number: placedOrder.order_number, days: placedOrder.lead_time_days }) }}</span>
        <router-link to="/orders" class="banner-link">{{ t('restocking.viewOrders') }}</router-link>
      </div>
      <div v-if="submitError" class="error">{{ submitError }}</div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommended') }} ({{ plan.items.length }})</h3>
          <button
            class="place-order-btn"
            :disabled="!plan.items.length || submitting || refreshing"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>
        <div v-if="!plan.items.length" class="empty-state">{{ t('restocking.noItems') }}</div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.item') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th class="num">{{ t('restocking.table.growth') }}</th>
                <th class="num">{{ t('restocking.table.needed') }}</th>
                <th class="num">{{ t('restocking.table.quantity') }}</th>
                <th class="num">{{ t('restocking.table.unitCost') }}</th>
                <th class="num">{{ t('restocking.table.lineCost') }}</th>
                <th class="num">{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in plan.items" :key="item.item_sku">
                <td><strong>{{ item.item_sku }}</strong></td>
                <td>{{ translateProductName(item.item_name) }}</td>
                <td><span :class="['badge', item.trend]">{{ t(`trends.${item.trend}`) }}</span></td>
                <td class="num">{{ item.growth_pct > 0 ? '+' : '' }}{{ item.growth_pct }}%</td>
                <td class="num">{{ item.quantity_needed.toLocaleString() }}</td>
                <td class="num">
                  <strong>{{ item.quantity.toLocaleString() }}</strong>
                  <span v-if="item.partial" class="badge warning partial">{{ t('restocking.partial') }}</span>
                </td>
                <td class="num">{{ moneyExact(item.unit_cost) }}</td>
                <td class="num"><strong>{{ money(item.line_cost) }}</strong></td>
                <td class="num">{{ t('restocking.leadTimeDays', { days: item.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

const BUDGET_STEP = 500
const DEBOUNCE_MS = 200

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, translateProductName } = useI18n()

    const loading = ref(true)
    const refreshing = ref(false)
    const error = ref(null)
    const submitting = ref(false)
    const submitError = ref(null)
    const placedOrder = ref(null)

    const budget = ref(0)
    const maxBudget = ref(BUDGET_STEP)
    const plan = ref({ items: [], total_cost: 0, remaining: 0, candidate_count: 0 })

    // Budgets are held in USD; display converts to the active currency.
    const money = (amount) => formatCurrency(amount, currentCurrency.value)
    const moneyExact = (amount) => formatCurrencyWithDecimals(amount, currentCurrency.value, 2)

    const fillPercent = computed(() => (maxBudget.value ? (budget.value / maxBudget.value) * 100 : 0))

    // The order ships when its slowest supplier delivers.
    const leadTime = computed(() =>
      plan.value.items.reduce((max, item) => Math.max(max, item.lead_time_days), 0)
    )

    // Guards against an older, slower response overwriting a newer one while dragging.
    let requestId = 0
    const loadPlan = async (value) => {
      const id = ++requestId
      refreshing.value = true
      try {
        const data = await api.getRestockingRecommendations(value)
        if (id !== requestId) return
        plan.value = data
        maxBudget.value = data.max_budget || BUDGET_STEP
      } catch (err) {
        if (id === requestId) error.value = 'Failed to load recommendations: ' + err.message
      } finally {
        if (id === requestId) refreshing.value = false
      }
    }

    let debounceTimer = null
    watch(budget, (value) => {
      placedOrder.value = null
      submitError.value = null
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(() => loadPlan(value), DEBOUNCE_MS)
    })

    const placeOrder = async () => {
      submitting.value = true
      submitError.value = null
      try {
        placedOrder.value = await api.createRestockingOrder(budget.value)
      } catch (err) {
        submitError.value = err.response?.data?.detail || 'Failed to place order: ' + err.message
      } finally {
        submitting.value = false
      }
    }

    onMounted(async () => {
      try {
        // First call (budget 0) tells us the slider range; start the slider at half of it.
        await loadPlan(0)
        budget.value = Math.round(maxBudget.value / 2 / BUDGET_STEP) * BUDGET_STEP
        clearTimeout(debounceTimer)
        await loadPlan(budget.value)
      } finally {
        loading.value = false
      }
    })

    onBeforeUnmount(() => clearTimeout(debounceTimer))

    return {
      t,
      translateProductName,
      BUDGET_STEP,
      loading,
      refreshing,
      error,
      submitting,
      submitError,
      placedOrder,
      budget,
      maxBudget,
      plan,
      fillPercent,
      leadTime,
      money,
      moneyExact,
      placeOrder
    }
  }
}
</script>

<style scoped>
.budget-card {
  margin-bottom: 1.5rem;
}

.budget-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 1rem;
  margin-bottom: 1rem;
}

.budget-label {
  color: #64748b;
  font-size: 0.875rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.budget-value {
  font-size: 2.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
}

.budget-slider {
  width: 100%;
  height: 0.5rem;
  appearance: none;
  -webkit-appearance: none;
  border-radius: 999px;
  background: linear-gradient(to right, #2563eb var(--fill), #e2e8f0 var(--fill));
  outline: none;
  cursor: pointer;
}

.budget-slider:focus-visible {
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.3);
}

.budget-slider::-webkit-slider-thumb {
  -webkit-appearance: none;
  width: 1.375rem;
  height: 1.375rem;
  border-radius: 50%;
  background: #ffffff;
  border: 3px solid #2563eb;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.2);
}

.budget-slider::-moz-range-thumb {
  width: 1.125rem;
  height: 1.125rem;
  border-radius: 50%;
  background: #ffffff;
  border: 3px solid #2563eb;
}

.budget-scale {
  display: flex;
  justify-content: space-between;
  margin-top: 0.5rem;
  color: #64748b;
  font-size: 0.813rem;
}

.budget-hint {
  margin: 0.75rem 0 0;
  color: #64748b;
  font-size: 0.875rem;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
}

.place-order-btn {
  background: #0f172a;
  color: #ffffff;
  border: none;
  border-radius: 8px;
  padding: 0.625rem 1.25rem;
  font-size: 0.938rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s ease;
}

.place-order-btn:hover:not(:disabled) {
  background: #1e293b;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.success-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  color: #065f46;
  border-radius: 10px;
  padding: 0.875rem 1.25rem;
  margin-bottom: 1.5rem;
  font-weight: 500;
}

.banner-link {
  color: #047857;
  font-weight: 600;
  white-space: nowrap;
}

.empty-state {
  padding: 2rem;
  text-align: center;
  color: #64748b;
}

.num {
  text-align: right;
}

.partial {
  margin-left: 0.5rem;
  font-size: 0.75rem;
}
</style>
