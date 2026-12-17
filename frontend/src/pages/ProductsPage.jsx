import { useEffect, useState } from "react";
import { BarChart3, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { productsApi } from "../api/services";
import { extractApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import {
  Badge,
  Button,
  Card,
  DataTable,
  ErrorAlert,
  Input,
  LoadingState,
  Modal,
  PageHeader,
  Pagination,
  SuccessAlert,
  Textarea,
} from "../components/ui";
import { formatCurrency } from "../utils/formatters";

const EMPTY_FORM = {
  sku: "",
  name: "",
  category: "",
  description: "",
  unit_price: "",
  cost_price: "0.00",
  stock_quantity: 0,
  low_stock_threshold: 10,
  is_active: true,
};

export function ProductsPage() {
  const { isAdmin } = useAuth();

  const [products, setProducts] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [lowStockOnly, setLowStockOnly] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  const [perfModal, setPerfModal] = useState({ open: false, data: null, loading: false });

  const loadProducts = async (targetPage = page) => {
    setLoading(true);
    setError("");
    try {
      const params = { page: targetPage };
      if (search.trim()) params.search = search.trim();
      if (lowStockOnly) params.low_stock = "true";

      const res = await productsApi.list(params);
      setProducts(res.data?.results || []);
      setTotalCount(res.data?.count || 0);
    } catch (err) {
      setError(extractApiError(err, "Failed to load products."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProducts(page);
  }, [page, lowStockOnly]);

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setModalOpen(true);
  };

  const openEdit = (p) => {
    setEditing(p);
    setForm({
      sku: p.sku || "",
      name: p.name || "",
      category: p.category || "",
      description: p.description || "",
      unit_price: p.unit_price || "",
      cost_price: p.cost_price || "0.00",
      stock_quantity: p.stock_quantity ?? 0,
      low_stock_threshold: p.low_stock_threshold ?? 10,
      is_active: Boolean(p.is_active),
    });
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const payload = {
        ...form,
        stock_quantity: Number(form.stock_quantity),
        low_stock_threshold: Number(form.low_stock_threshold),
      };
      if (editing) {
        await productsApi.update(editing.id, payload);
        setSuccess("Product updated successfully.");
      } else {
        await productsApi.create(payload);
        setSuccess("Product created successfully.");
      }
      setModalOpen(false);
      loadProducts(page);
    } catch (err) {
      setError(extractApiError(err, "Failed to save product."));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (p) => {
    if (!window.confirm(`Delete product "${p.name}"?`)) return;
    setError("");
    setSuccess("");
    try {
      await productsApi.remove(p.id);
      setSuccess("Product deleted.");
      loadProducts(page);
    } catch (err) {
      setError(extractApiError(err, "Cannot delete product (it may be referenced by existing sales)."));
    }
  };

  const openPerformance = async (p) => {
    setPerfModal({ open: true, data: null, loading: true });
    try {
      const res = await productsApi.performance(p.id);
      setPerfModal({ open: true, data: res.data, loading: false });
    } catch (err) {
      setPerfModal({ open: false, data: null, loading: false });
      setError(extractApiError(err, "Failed to load product performance."));
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Products & Inventory"
        description="Monitor catalog pricing, stock thresholds, and product revenue performance."
        actions={
          isAdmin && (
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Add Product
            </Button>
          )
        }
      />

      {error && <ErrorAlert message={error} onDismiss={() => setError("")} />}
      {success && <SuccessAlert message={success} onDismiss={() => setSuccess("")} />}

      <Card>
        <div className="flex flex-wrap items-center gap-3 border-b border-zinc-800/80 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setPage(1);
              loadProducts(1);
            }}
            className="flex flex-1 items-center gap-2"
          >
            <div className="relative min-w-[200px] flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search SKU, product name, category..."
                className="w-full rounded-lg border border-zinc-800 bg-[#09090b] py-2 pl-9 pr-3 text-sm text-zinc-100 placeholder-zinc-500 focus:border-red-500/60 focus:outline-none"
              />
            </div>
            <Button type="submit" variant="secondary">
              Search
            </Button>
          </form>

          <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-zinc-800 bg-[#09090b] px-3 py-2 text-xs text-zinc-300">
            <input
              type="checkbox"
              checked={lowStockOnly}
              onChange={(e) => {
                setPage(1);
                setLowStockOnly(e.target.checked);
              }}
              className="accent-red-600"
            />
            Low Stock Only
          </label>
        </div>

        {loading ? (
          <LoadingState message="Loading products..." />
        ) : (
          <>
            <DataTable
              data={products}
              emptyMessage="No products found."
              columns={[
                { key: "sku", label: "SKU" },
                {
                  key: "name",
                  label: "Product",
                  render: (row) => (
                    <div>
                      <p className="font-medium text-zinc-100">{row.name}</p>
                      <p className="text-xs text-zinc-400">{row.category}</p>
                    </div>
                  ),
                },
                {
                  key: "unit_price",
                  label: "Price",
                  render: (row) => formatCurrency(row.unit_price),
                },
                {
                  key: "stock_quantity",
                  label: "Stock",
                  render: (row) =>
                    row.is_low_stock ? (
                      <Badge tone="danger">{row.stock_quantity} (Low)</Badge>
                    ) : (
                      <span>{row.stock_quantity}</span>
                    ),
                },
                { key: "units_sold", label: "Units Sold" },
                {
                  key: "total_revenue",
                  label: "Revenue",
                  render: (row) => formatCurrency(row.total_revenue),
                },
                {
                  key: "is_active",
                  label: "Status",
                  render: (row) => (
                    <Badge tone={row.is_active ? "success" : "neutral"}>
                      {row.is_active ? "Active" : "Inactive"}
                    </Badge>
                  ),
                },
                {
                  key: "actions",
                  label: "Actions",
                  render: (row) => (
                    <div className="flex items-center gap-1.5">
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => openPerformance(row)}
                        title="Performance"
                      >
                        <BarChart3 className="h-3.5 w-3.5" />
                      </Button>
                      {isAdmin && (
                        <>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => openEdit(row)}
                            title="Edit Product"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => handleDelete(row)}
                            title="Delete Product"
                          >
                            <Trash2 className="h-3.5 w-3.5 text-red-400" />
                          </Button>
                        </>
                      )}
                    </div>
                  ),
                },
              ]}
            />
            <Pagination page={page} totalCount={totalCount} onPageChange={setPage} />
          </>
        )}
      </Card>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? "Edit Product" : "Add Product"}
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Input
              label="SKU *"
              value={form.sku}
              onChange={(e) => setForm({ ...form, sku: e.target.value })}
              required
            />
            <Input
              label="Category *"
              value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value })}
              required
            />
          </div>
          <Input
            label="Product Name *"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            required
          />
          <div className="grid grid-cols-2 gap-4">
            <Input
              label="Unit Price *"
              type="number"
              step="0.01"
              min="0.01"
              value={form.unit_price}
              onChange={(e) => setForm({ ...form, unit_price: e.target.value })}
              required
            />
            <Input
              label="Cost Price"
              type="number"
              step="0.01"
              min="0"
              value={form.cost_price}
              onChange={(e) => setForm({ ...form, cost_price: e.target.value })}
            />
            <Input
              label="Stock Quantity *"
              type="number"
              min="0"
              value={form.stock_quantity}
              onChange={(e) => setForm({ ...form, stock_quantity: e.target.value })}
              required
            />
            <Input
              label="Low Stock Threshold"
              type="number"
              min="0"
              value={form.low_stock_threshold}
              onChange={(e) =>
                setForm({ ...form, low_stock_threshold: e.target.value })
              }
            />
          </div>
          <Textarea
            label="Description"
            rows={2}
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
          />
          <label className="flex items-center gap-2 text-xs text-zinc-300">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
              className="accent-red-600"
            />
            Active for sale
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? "Saving..." : editing ? "Save Changes" : "Create Product"}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={perfModal.open}
        onClose={() => setPerfModal({ open: false, data: null, loading: false })}
        title="Product Performance"
      >
        {perfModal.loading ? (
          <LoadingState />
        ) : perfModal.data ? (
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3">
              <p className="text-xs text-zinc-400">Product</p>
              <p className="mt-1 font-medium text-zinc-100">{perfModal.data.name}</p>
            </div>
            <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3">
              <p className="text-xs text-zinc-400">Units Sold</p>
              <p className="mt-1 font-semibold text-zinc-100">
                {perfModal.data.units_sold}
              </p>
            </div>
            <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3">
              <p className="text-xs text-zinc-400">Total Revenue</p>
              <p className="mt-1 font-semibold text-zinc-100">
                {formatCurrency(perfModal.data.total_revenue)}
              </p>
            </div>
            <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3">
              <p className="text-xs text-zinc-400">Est. Gross Profit</p>
              <p className="mt-1 font-semibold text-emerald-300">
                {formatCurrency(perfModal.data.estimated_gross_profit)}
              </p>
            </div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
