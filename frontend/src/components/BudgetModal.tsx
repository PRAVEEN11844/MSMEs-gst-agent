import { useState, useEffect } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useToast } from "@/hooks/use-toast";
import { CategoryBudget, saveBudget } from "@/lib/insights-store";

interface BudgetModalProps {
  isOpen: boolean;
  onClose: () => void;
  editingBudget?: CategoryBudget | null;
  targetMonth: string;
}

const COMMON_CATEGORIES = [
  "Shopping",
  "Utilities",
  "Office Supplies",
  "Equipment",
  "Transport",
  "Food & Dining",
  "Marketing",
  "Professional Fees",
  "Raw Materials",
  "Healthcare",
  "Entertainment",
  "Other",
];

export const BudgetModal = ({
  isOpen,
  onClose,
  editingBudget,
  targetMonth,
}: BudgetModalProps) => {
  const [category, setCategory] = useState("");
  const [customCategory, setCustomCategory] = useState("");
  const [monthlyLimit, setMonthlyLimit] = useState("");
  const [notes, setNotes] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const { toast } = useToast();

  useEffect(() => {
    if (editingBudget) {
      if (COMMON_CATEGORIES.includes(editingBudget.category)) {
        setCategory(editingBudget.category);
        setCustomCategory("");
      } else {
        setCategory("Custom");
        setCustomCategory(editingBudget.category);
      }
      setMonthlyLimit(String(editingBudget.monthly_limit));
      setNotes(editingBudget.notes || "");
    } else {
      setCategory(COMMON_CATEGORIES[0]);
      setCustomCategory("");
      setMonthlyLimit("");
      setNotes("");
    }
  }, [editingBudget, isOpen]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const finalCategory = category === "Custom" ? customCategory.trim() : category;
    const limitNum = parseFloat(monthlyLimit.replace(/[^0-9.]/g, ""));

    if (!finalCategory) {
      toast({ title: "Validation Error", description: "Please specify a category name.", variant: "destructive" });
      return;
    }
    if (isNaN(limitNum) || limitNum <= 0) {
      toast({ title: "Validation Error", description: "Please enter a valid monthly limit greater than zero.", variant: "destructive" });
      return;
    }

    setIsSubmitting(true);
    try {
      await saveBudget({
        category: finalCategory,
        monthly_limit: limitNum,
        month: targetMonth || undefined,
        notes,
      });
      toast({
        title: "Budget Saved",
        description: `Monthly budget for ${finalCategory} set to ₹${limitNum.toLocaleString()}.`,
      });
      onClose();
    } catch (err: any) {
      toast({
        title: "Failed to save budget",
        description: err.message || "Unknown error",
        variant: "destructive",
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-[425px]">
        <DialogHeader>
          <DialogTitle>{editingBudget ? "Edit Category Budget" : "Create Category Budget"}</DialogTitle>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-4 py-2">
          <div className="space-y-2">
            <Label htmlFor="category">Category</Label>
            <select
              id="category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full h-10 px-3 rounded-md border border-input bg-background text-sm focus:outline-none focus:ring-2 focus:ring-ring"
            >
              {COMMON_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
              <option value="Custom">+ Custom Category</option>
            </select>
          </div>

          {category === "Custom" && (
            <div className="space-y-2">
              <Label htmlFor="custom-category">Custom Category Name</Label>
              <Input
                id="custom-category"
                placeholder="e.g. Software Subscriptions"
                value={customCategory}
                onChange={(e) => setCustomCategory(e.target.value)}
                required
              />
            </div>
          )}

          <div className="space-y-2">
            <Label htmlFor="monthly-limit">Monthly Spending Limit (₹)</Label>
            <Input
              id="monthly-limit"
              type="number"
              min="1"
              step="any"
              placeholder="e.g. 15000"
              value={monthlyLimit}
              onChange={(e) => setMonthlyLimit(e.target.value)}
              required
            />
            <p className="text-[11px] text-muted-foreground">
              Automated alerts trigger at 70%, 90%, and 100% utilization.
            </p>
          </div>

          <div className="space-y-2">
            <Label htmlFor="notes">Notes / Purpose (Optional)</Label>
            <Input
              id="notes"
              placeholder="e.g. Approved Q1 operational budget"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>

          <DialogFooter className="pt-2">
            <Button type="button" variant="outline" onClick={onClose} disabled={isSubmitting}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting} className="gradient-primary">
              {isSubmitting ? "Saving..." : editingBudget ? "Update Budget" : "Set Budget"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
};

