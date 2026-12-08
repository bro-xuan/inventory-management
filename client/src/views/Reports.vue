<template>
  <div class="reports">
    <div class="page-header">
      <h2>{{ t('reports.title') }}</h2>
      <p>{{ t('reports.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else-if="!monthlyData.length" class="card empty-state">{{ t('reports.noData') }}</div>
    <div v-else>
      <div class="stats-grid">
        <div class="stat-card">
          <div class="stat-label">{{ t('reports.summary.totalRevenue') }}</div>
          <div class="stat-value">{{ money(totalRevenue) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('reports.summary.avgMonthlyRevenue') }}</div>
          <div class="stat-value">{{ money(avgMonthlyRevenue) }}</div>
        </div>
        <div class="stat-card info">
          <div class="stat-label">{{ t('reports.summary.totalOrders') }}</div>
          <div class="stat-value">{{ totalOrders.toLocaleString() }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('reports.summary.bestQuarter') }}</div>
          <div class="stat-value">{{ bestQuarter || '-' }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('reports.quarterly') }}</h3>
        </div>
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('reports.table.quarter') }}</th>
                <th class="num">{{ t('reports.table.totalOrders') }}</th>
                <th class="num">{{ t('reports.table.totalRevenue') }}</th>
                <th class="num">{{ t('reports.table.avgOrderValue') }}</th>
                <th class="num">{{ t('reports.table.fulfillmentRate') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="q in quarterlyData" :key="q.quarter">
                <td><strong>{{ q.quarter }}</strong></td>
                <td class="num">{{ q.total_orders }}</td>
                <td class="num">{{ money(q.total_revenue) }}</td>
                <td class="num">{{ money(q.avg_order_value) }}</td>
                <td class="num">
                  <span :class="['badge', fulfillmentClass(q.fulfillment_rate)]">{{ q.fulfillment_rate }}%</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('reports.monthlyTrend') }}</h3>
        </div>
        <div class="bar-chart" role="img" :aria-label="t('reports.monthlyTrend')">
          <div v-for="bar in chartBars" :key="bar.month" class="bar-wrapper">
            <div class="bar-container">
              <div class="bar" :style="{ height: bar.percent + '%' }" :title="money(bar.revenue)"></div>
            </div>
            <div class="bar-label">{{ bar.label }}</div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('reports.monthOverMonth') }}</h3>
        </div>
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('reports.table.month') }}</th>
                <th class="num">{{ t('reports.table.orders') }}</th>
                <th class="num">{{ t('reports.table.revenue') }}</th>
                <th class="num">{{ t('reports.table.change') }}</th>
                <th class="num">{{ t('reports.table.growthRate') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in monthOverMonth" :key="row.month">
                <td><strong>{{ row.label }}</strong></td>
                <td class="num">{{ row.order_count }}</td>
                <td class="num">{{ money(row.revenue) }}</td>
                <td class="num" :class="changeClass(row.change)">{{ formatChange(row.change) }}</td>
                <td class="num" :class="changeClass(row.change)">{{ formatGrowth(row.growth) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useFilters } from '../composables/useFilters'
import { useI18n } from '../composables/useI18n'
import { formatCurrency } from '../utils/currency'

export default {
  name: 'Reports',
  setup() {
    const { t, currentLocale, currentCurrency } = useI18n()
    const { selectedPeriod, selectedLocation, selectedCategory, selectedStatus, getCurrentFilters } = useFilters()

    const loading = ref(true)
    const error = ref(null)
    const quarterlyData = ref([])
    const monthlyData = ref([])

    const loadData = async () => {
      try {
        loading.value = true
        error.value = null
        const filters = getCurrentFilters()
        const [quarterly, monthly] = await Promise.all([
          api.getQuarterlyReports(filters),
          api.getMonthlyTrends(filters)
        ])
        quarterlyData.value = quarterly
        monthlyData.value = monthly
      } catch (err) {
        error.value = 'Failed to load reports: ' + err.message
      } finally {
        loading.value = false
      }
    }

    watch([selectedPeriod, selectedLocation, selectedCategory, selectedStatus], loadData)
    onMounted(loadData)

    const money = (amount) => formatCurrency(amount, currentCurrency.value)

    // "2025-03" -> "Mar 2025" / "2025年3月", following the active locale.
    const formatMonth = (monthStr) => {
      const [year, month] = monthStr.split('-').map(Number)
      const date = new Date(year, month - 1, 1)
      if (isNaN(date.getTime())) return monthStr
      const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
      return date.toLocaleDateString(locale, { year: 'numeric', month: 'short' })
    }

    const totalRevenue = computed(() => monthlyData.value.reduce((sum, m) => sum + m.revenue, 0))
    const totalOrders = computed(() => monthlyData.value.reduce((sum, m) => sum + m.order_count, 0))
    const avgMonthlyRevenue = computed(() =>
      monthlyData.value.length ? totalRevenue.value / monthlyData.value.length : 0
    )
    const bestQuarter = computed(() => {
      const best = quarterlyData.value.reduce((top, q) => (!top || q.total_revenue > top.total_revenue ? q : top), null)
      return best ? best.quarter : ''
    })

    // Max revenue is computed once per data change rather than once per bar.
    const chartBars = computed(() => {
      const max = Math.max(0, ...monthlyData.value.map(m => m.revenue))
      return monthlyData.value.map(m => ({
        month: m.month,
        revenue: m.revenue,
        label: formatMonth(m.month),
        percent: max ? (m.revenue / max) * 100 : 0
      }))
    })

    const monthOverMonth = computed(() =>
      monthlyData.value.map((m, i) => {
        const prev = i > 0 ? monthlyData.value[i - 1].revenue : null
        return {
          ...m,
          label: formatMonth(m.month),
          change: prev === null ? null : m.revenue - prev,
          growth: prev ? ((m.revenue - prev) / prev) * 100 : null
        }
      })
    )

    const formatChange = (change) => {
      if (change === null) return '-'
      const sign = change > 0 ? '+' : change < 0 ? '-' : ''
      return sign + money(Math.abs(change))
    }

    const formatGrowth = (growth) => {
      if (growth === null) return '-'
      return (growth > 0 ? '+' : '') + growth.toFixed(1) + '%'
    }

    const changeClass = (change) => {
      if (!change) return ''
      return change > 0 ? 'positive-change' : 'negative-change'
    }

    const fulfillmentClass = (rate) => {
      if (rate >= 90) return 'success'
      if (rate >= 75) return 'warning'
      return 'danger'
    }

    return {
      t,
      loading,
      error,
      quarterlyData,
      monthlyData,
      totalRevenue,
      totalOrders,
      avgMonthlyRevenue,
      bestQuarter,
      chartBars,
      monthOverMonth,
      money,
      formatChange,
      formatGrowth,
      changeClass,
      fulfillmentClass
    }
  }
}
</script>

<style scoped>
.card {
  margin-bottom: 1.5rem;
}

.num {
  text-align: right;
}

.empty-state {
  padding: 3rem;
  text-align: center;
  color: #64748b;
}

.bar-chart {
  display: flex;
  align-items: flex-end;
  justify-content: space-around;
  gap: 0.5rem;
  padding: 1rem 0.5rem 0;
}

.bar-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  flex: 1;
  max-width: 5rem;
}

.bar-container {
  height: 12.5rem;
  display: flex;
  align-items: flex-end;
  width: 100%;
}

.bar {
  width: 100%;
  min-height: 2px;
  background: linear-gradient(to top, #3b82f6, #60a5fa);
  border-radius: 4px 4px 0 0;
  transition: height 0.3s ease;
}

.bar:hover {
  background: linear-gradient(to top, #2563eb, #3b82f6);
}

.bar-label {
  margin-top: 0.75rem;
  font-size: 0.75rem;
  color: #64748b;
  text-align: center;
  white-space: nowrap;
}

.positive-change {
  color: #16a34a;
  font-weight: 600;
}

.negative-change {
  color: #dc2626;
  font-weight: 600;
}
</style>
