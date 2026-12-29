import { expect, test } from "@playwright/test";

const pin = process.env.E2E_PIN ?? "123456";

async function loginThroughKeypad(page: import("@playwright/test").Page) {
  await page.goto("/login");
  for (const digit of pin) {
    await page.getByRole("button", { name: `Enter ${digit}` }).click();
  }
  await expect(page).toHaveURL(/\/dashboard$/);
}

async function createAccount(
  page: import("@playwright/test").Page,
  accountName: string,
) {
  await page.goto("/accounts");
  await page.getByRole("button", { name: "Add Account" }).click();
  await page.getByLabel("Account name").fill(accountName);
  await page.getByRole("button", { name: "Create Account" }).click();
  await expect(page.getByText(accountName).first()).toBeVisible();
}

async function createIncomeTransaction(
  page: import("@playwright/test").Page,
  transactionName: string,
  accountName?: string,
  amount = "10",
) {
  await page.goto("/transactions/add");
  await page.getByRole("button", { name: "income", exact: true }).click();
  for (const digit of amount) {
    await page.getByRole("button", { name: digit, exact: true }).click();
  }
  await page.getByRole("button", { name: /Continue to Details/ }).click();
  if (accountName) {
    const destinationSection = page
      .locator("section")
      .filter({ has: page.getByRole("heading", { name: "Receive To Account" }) });
    await destinationSection.getByText(accountName, { exact: true }).click();
  }
  await page.getByRole("button", { name: /Continue/ }).click();
  await page.getByRole("textbox", { name: "Transaction name" }).fill(transactionName);
  await page.getByRole("button", { name: "Save Transaction" }).click();
  await expect(page.getByText(transactionName)).toBeVisible();
}

async function createTransaction(
  page: import("@playwright/test").Page,
  type: "expense" | "transfer",
  transactionName: string,
  amount: string,
  sourceAccount: string,
  destinationAccount?: string,
) {
  await page.goto("/transactions/add");
  await page.getByRole("button", { name: type, exact: true }).click();
  for (const digit of amount) {
    await page.getByRole("button", { name: digit, exact: true }).click();
  }
  await page.getByRole("button", { name: /Continue to Details/ }).click();

  const sourceSection = page
    .locator("section")
    .filter({ has: page.getByRole("heading", { name: type === "expense" ? "Pay From Account" : "From Account" }) });
  await sourceSection.getByText(sourceAccount, { exact: true }).click();

  if (destinationAccount) {
    const destinationSection = page
      .locator("section")
      .filter({ has: page.getByRole("heading", { name: "To Account" }) });
    await destinationSection.getByText(destinationAccount, { exact: true }).click();
  }

  await page.getByRole("button", { name: /Continue/ }).click();
  await page.getByRole("textbox", { name: "Transaction name" }).fill(transactionName);
  await page.getByRole("button", { name: "Save Transaction" }).click();
  await expect(page).toHaveURL(/\/transactions$/);
  await expect(page.getByText(transactionName).first()).toBeVisible();
}

test("rejects an invalid PIN", async ({ page }) => {
  await page.goto("/login");
  for (const digit of "999999") {
    await page.getByRole("button", { name: `Enter ${digit}` }).click();
  }
  await expect(page.getByText("Invalid PIN")).toBeVisible();
});

test("redirects protected pages and loads dashboard and accounts after login", async ({
  page,
}) => {
  await page.goto("/accounts");
  await expect(page).toHaveURL(/\/login$/);

  await loginThroughKeypad(page);
  const accountName = `E2E Account ${Date.now()}`;
  await createAccount(page, accountName);
  await expect(
    page.getByRole("heading", { name: "Accounts", exact: true }),
  ).toBeVisible();
  await expect(page.getByText(accountName).first()).toBeVisible();
});

test("shows an error when an account name already exists", async ({ page }) => {
  await loginThroughKeypad(page);

  const accountName = `E2E Duplicate ${Date.now()}`;
  await createAccount(page, accountName);
  await page.getByRole("button", { name: "Add Account" }).click();
  await page.getByLabel("Account name").fill(accountName);
  await page.getByRole("button", { name: "Create Account" }).click();

  await expect(page.getByText("Account name already exists")).toBeVisible();
});

test("creates an income transaction through the browser", async ({ page }) => {
  await loginThroughKeypad(page);

  const accountName = `E2E Account ${Date.now()}`;
  await createAccount(page, accountName);

  const transactionName = `E2E income ${Date.now()}`;
  await createIncomeTransaction(page, transactionName);
});

test("filters transactions by search text", async ({ page }) => {
  await loginThroughKeypad(page);

  const accountName = `E2E Search Account ${Date.now()}`;
  await createAccount(page, accountName);
  const unrelatedName = `E2E Other ${Date.now()}`;
  await createIncomeTransaction(page, unrelatedName);
  const transactionName = `E2E Search ${Date.now()}`;
  await createIncomeTransaction(page, transactionName);

  await page.getByRole("searchbox", { name: "Search transactions" }).fill(transactionName);
  await expect(page.getByText(transactionName)).toBeVisible();
  await expect(page.getByText(unrelatedName)).not.toBeVisible();
});

test("creates an expense and transfer with selected accounts", async ({ page }) => {
  await loginThroughKeypad(page);

  const accountSuffix = Date.now().toString(36).slice(-5);
  const sourceAccount = `S${accountSuffix}`;
  const destinationAccount = `D${accountSuffix}`;
  await createAccount(page, sourceAccount);
  await createAccount(page, destinationAccount);
  await createIncomeTransaction(page, `E2E Fund ${Date.now()}`, sourceAccount, "100");

  const expenseName = `E2E Expense ${Date.now()}`;
  await createTransaction(page, "expense", expenseName, "25", sourceAccount);

  const transferName = `E2E Transfer ${Date.now()}`;
  await createTransaction(
    page,
    "transfer",
    transferName,
    "10",
    sourceAccount,
    destinationAccount,
  );
});

test("blocks zero-value transaction and requires a transaction name", async ({ page }) => {
  await loginThroughKeypad(page);
  const accountName = `V${Date.now().toString(36).slice(-5)}`;
  await createAccount(page, accountName);
  await createIncomeTransaction(page, `E2E Validation Funding ${Date.now()}`, accountName);

  await page.goto("/transactions/add");
  await expect(page.getByRole("button", { name: /Continue to Details/ })).toBeDisabled();
  await page.getByRole("button", { name: "1", exact: true }).click();
  await page.getByRole("button", { name: /Continue to Details/ }).click();
  await page.getByRole("button", { name: new RegExp(accountName) }).click();
  await page.getByRole("button", { name: /Continue/ }).click();
  await expect(page.getByRole("button", { name: "Save Transaction" })).toBeDisabled();
  await page.getByRole("textbox", { name: "Transaction name" }).fill(`E2E Named ${Date.now()}`);
  await expect(page.getByRole("button", { name: "Save Transaction" })).toBeEnabled();
});

test("grays out source accounts that cannot cover transaction amount", async ({ page }) => {
  await loginThroughKeypad(page);
  const emptyAccount = `Z${Date.now().toString(36).slice(-5)}`;
  await createAccount(page, emptyAccount);

  await page.goto("/transactions/add");
  await page.getByRole("button", { name: "1", exact: true }).click();
  await page.getByRole("button", { name: /Continue to Details/ }).click();

  await expect(page.getByRole("button", { name: new RegExp(emptyAccount) })).toBeDisabled();
});

test("disables template save when required account is missing", async ({ page }) => {
  await loginThroughKeypad(page);
  await page.route("**/api/v1/templates", async (route) => {
    await route.fulfill({
      json: [
        {
          id: "e2e-template-without-account",
          name: "E2E Template Missing Account",
          type: "expense",
          category: "other",
          from_account_id: null,
          to_account_id: null,
          jar_id: null,
          amount: 2500,
          is_archived: false,
        },
      ],
    });
  });

  await page.goto("/transactions/add?templateId=e2e-template-without-account");
  await expect(page.getByText("Step 3 of 3")).toBeVisible();
  await expect(page.getByRole("button", { name: "Save Transaction" })).toBeDisabled();
  await expect(page.getByText(/Choose a valid account before saving/)).toBeVisible();
});

test("edits a transaction and verifies changed details", async ({ page }) => {
  await loginThroughKeypad(page);
  const accountName = `E2E Edit Account ${Date.now()}`;
  await createAccount(page, accountName);
  const transactionName = `E2E Before Edit ${Date.now()}`;
  await createIncomeTransaction(page, transactionName);

  const transactionLink = page.getByRole("link", {
    name: new RegExp(transactionName),
  });
  await transactionLink.click();
  await expect(page).toHaveURL(/\/transactions\/edit\?/);
  const updatedName = `E2E After Edit ${Date.now()}`;
  await page.getByPlaceholder("What was this for?").fill(updatedName);
  await page.getByRole("button", { name: "Save Changes" }).click();
  await expect(page).toHaveURL(/\/transactions$/);
  await expect(page.getByRole("heading", { name: updatedName, exact: true })).toBeVisible();
});

test("edits, archives, and restores an account", async ({ page }) => {
  await loginThroughKeypad(page);
  const originalName = `E2E Account Lifecycle ${Date.now()}`;
  const updatedName = `${originalName} Updated`;
  await createAccount(page, originalName);

  const accountCard = page.locator("article").filter({ hasText: originalName });
  await accountCard.getByRole("button", { name: "Edit" }).click();
  await page.getByLabel("Account Name").fill(updatedName);
  await page.getByRole("button", { name: "Save Changes" }).click();
  await expect(page.getByText(updatedName).first()).toBeVisible();

  const updatedCard = page.locator("article").filter({ hasText: updatedName });
  await updatedCard.getByRole("button", { name: "Archive" }).click();
  await page
    .getByRole("heading", { name: "Archive account?" })
    .locator("..")
    .getByRole("button", { name: "Archive", exact: true })
    .click();
  await expect(page.getByText(updatedName).first()).not.toBeVisible();

  await page.getByRole("button", { name: /Archived Accounts/ }).click();
  const archivedCard = page.locator("article").filter({ hasText: updatedName });
  await expect(archivedCard).toBeVisible();
  await archivedCard.getByRole("button", { name: "Unarchive" }).click();
  await page
    .getByRole("heading", { name: "Unarchive account?" })
    .locator("..")
    .getByRole("button", { name: "Unarchive", exact: true })
    .click();
  await expect(page.getByText(updatedName).first()).toBeVisible();
});

test("filters transactions by type and amount range", async ({ page }) => {
  await loginThroughKeypad(page);
  const accountName = `F${Date.now()}`;
  await createAccount(page, accountName);
  await createIncomeTransaction(page, `E2E Filter Funding ${Date.now()}`, accountName, "100");
  const incomeName = `E2E Filter Income ${Date.now()}`;
  const expenseName = `E2E Filter Expense ${Date.now()}`;
  await createIncomeTransaction(page, incomeName);
  await createTransaction(page, "expense", expenseName, "25", accountName);

  await page.getByRole("button", { name: "Expense", exact: true }).click();
  await expect(page.getByText(expenseName)).toBeVisible();
  await expect(page.getByText(incomeName)).not.toBeVisible();

  await page.getByRole("button", { name: "Show filters" }).click();
  await page.getByLabel("Min amount (₹)").fill("20");
  await page.getByLabel("Max amount (₹)").fill("30");
  await page.getByRole("button", { name: "Apply" }).click();
  await expect(page.getByText(expenseName)).toBeVisible();
  await page.getByRole("button", { name: "Show filters" }).click();
  await page.getByRole("button", { name: "Reset" }).click();
  await expect(page.getByText(incomeName)).toBeVisible();
});

test("shows mobile-only guidance at desktop viewport", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Paisa is designed for mobile" })).toBeVisible();
  await expect(page.getByText(/Open Paisa on your phone or make this window narrower/)).toBeVisible();
});
