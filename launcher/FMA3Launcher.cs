// language: C#, file: launcher/FMA3Launcher.cs, target: Windows 10/11, .NET Framework 4.x (csc 4.0.30319, C# 5)
// Fullmetal Alchemist 3 â€” Recomp Launcher: single-file WinForms front end for ps2EntryRunner.exe.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Windows.Forms;

namespace Fma3Launcher
{
    internal static class Theme
    {
        public static readonly Color Bg = Color.FromArgb(0x14, 0x16, 0x1C);
        public static readonly Color HeaderBg = Color.FromArgb(0x1B, 0x1E, 0x26);
        public static readonly Color StripBg = Color.FromArgb(0x17, 0x1A, 0x22);
        public static readonly Color Card = Color.FromArgb(0x1B, 0x1E, 0x26);
        public static readonly Color CardBorder = Color.FromArgb(0x2A, 0x31, 0x40);
        public static readonly Color InputBg = Color.FromArgb(0x22, 0x27, 0x36);
        public static readonly Color InputBorder = Color.FromArgb(0x3A, 0x43, 0x58);
        public static readonly Color Accent = Color.FromArgb(0xE0, 0xA9, 0x3C);
        public static readonly Color AccentHover = Color.FromArgb(0xF0, 0xBD, 0x55);
        public static readonly Color AccentPress = Color.FromArgb(0xC4, 0x92, 0x2F);
        public static readonly Color Text = Color.FromArgb(0xEE, 0xF1, 0xF7);
        public static readonly Color Muted = Color.FromArgb(0x8F, 0x98, 0xAB);
        public static readonly Color Ok = Color.FromArgb(0x67, 0xD3, 0x91);
        public static readonly Color Bad = Color.FromArgb(0xE0, 0x68, 0x68);
        public static readonly Color LogBg = Color.FromArgb(0x0D, 0x0F, 0x14);
        public static readonly Color SecondaryFill = Color.FromArgb(0x26, 0x2C, 0x3A);
        public static readonly Color SecondaryHover = Color.FromArgb(0x32, 0x3A, 0x4D);
        public static readonly Color SecondaryPress = Color.FromArgb(0x1D, 0x22, 0x30);
        public static readonly Color DisabledFill = Color.FromArgb(0x23, 0x27, 0x33);
        public static readonly Color DisabledText = Color.FromArgb(0x6B, 0x73, 0x85);

        public static GraphicsPath Rounded(Rectangle r, int radius)
        {
            GraphicsPath p = new GraphicsPath();
            int d = radius * 2;
            if (d <= 0) { p.AddRectangle(r); return p; }
            if (d > r.Width) d = r.Width;
            if (d > r.Height) d = r.Height;
            p.AddArc(r.X, r.Y, d, d, 180, 90);
            p.AddArc(r.Right - d, r.Y, d, d, 270, 90);
            p.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
            p.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
            p.CloseFigure();
            return p;
        }
    }

    internal class CardPanel : Panel
    {
        public CardPanel()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw |
                     ControlStyles.SupportsTransparentBackColor, true);
            BackColor = Theme.Card;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.Clear(Theme.Bg);
            g.SmoothingMode = SmoothingMode.AntiAlias;
            Rectangle r = new Rectangle(0, 0, Width - 1, Height - 1);
            using (GraphicsPath path = Theme.Rounded(r, 10))
            using (SolidBrush fill = new SolidBrush(Theme.Card))
            using (Pen border = new Pen(Theme.CardBorder, 1f))
            {
                g.FillPath(fill, path);
                g.DrawPath(border, path);
            }
        }
    }

    internal class FlatButton : Button
    {
        public int CornerRadius = 6;
        public Color FillColor = Theme.SecondaryFill;
        public Color HoverColor = Theme.SecondaryHover;
        public Color PressColor = Theme.SecondaryPress;
        public Color BorderColor = Theme.CardBorder;
        public int Glyph = 0; // 0 none, 1 play, 2 stop
        private bool _hover;
        private bool _down;

        public FlatButton()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw |
                     ControlStyles.SupportsTransparentBackColor, true);
            FlatStyle = FlatStyle.Flat;
            FlatAppearance.BorderSize = 0;
            BackColor = Color.Transparent;
            TabStop = true;
            Cursor = Cursors.Hand;
        }

        protected override void OnMouseEnter(EventArgs e) { _hover = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { _hover = false; _down = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnMouseDown(MouseEventArgs mevent) { _down = true; Invalidate(); base.OnMouseDown(mevent); }
        protected override void OnMouseUp(MouseEventArgs mevent) { _down = false; Invalidate(); base.OnMouseUp(mevent); }
        protected override void OnEnabledChanged(EventArgs e) { Invalidate(); base.OnEnabledChanged(e); }

        protected override void OnPaint(PaintEventArgs pevent)
        {
            Graphics g = pevent.Graphics;
            g.Clear(Parent != null ? Parent.BackColor : Theme.Bg);
            g.SmoothingMode = SmoothingMode.AntiAlias;

            Color fill = FillColor;
            Color fore = ForeColor;
            Color border = BorderColor;
            if (!Enabled)
            {
                fill = Theme.DisabledFill;
                fore = Theme.DisabledText;
                border = Theme.CardBorder;
            }
            else if (_down) fill = PressColor;
            else if (_hover) fill = HoverColor;

            Rectangle r = new Rectangle(0, 0, Width - 1, Height - 1);
            using (GraphicsPath path = Theme.Rounded(r, CornerRadius))
            using (SolidBrush b = new SolidBrush(fill))
            {
                g.FillPath(b, path);
                if (border.A > 0)
                {
                    using (Pen p = new Pen(border, 1f)) g.DrawPath(p, path);
                }
            }

            string text = Text ?? "";
            Size textSize = TextRenderer.MeasureText(g, text, Font, new Size(Width, Height),
                TextFormatFlags.NoPadding | TextFormatFlags.SingleLine | TextFormatFlags.NoPrefix);
            int glyphW = Glyph != 0 ? 14 : 0;
            int gap = Glyph != 0 ? 10 : 0;
            int total = glyphW + gap + textSize.Width;
            int startX = (Width - total) / 2;
            if (startX < 4) startX = 4;

            if (Glyph != 0)
            {
                float cy = Height / 2f;
                float gx = startX + 1;
                using (SolidBrush gb = new SolidBrush(fore))
                {
                    if (Glyph == 1)
                    {
                        PointF[] tri = new PointF[]
                        {
                            new PointF(gx, cy - 7.5f),
                            new PointF(gx, cy + 7.5f),
                            new PointF(gx + 13f, cy)
                        };
                        g.FillPolygon(gb, tri);
                    }
                    else if (Glyph == 2)
                    {
                        g.FillRectangle(gb, gx + 1f, cy - 5f, 10f, 10f);
                    }
                }
            }

            Rectangle tr = new Rectangle(startX + glyphW + gap, 0, Width - (startX + glyphW + gap), Height);
            TextRenderer.DrawText(g, text, Font, tr, fore,
                TextFormatFlags.VerticalCenter | TextFormatFlags.Left | TextFormatFlags.NoPrefix |
                TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis);
        }
    }

    internal class FlatCheck : CheckBox
    {
        private bool _hover;

        public FlatCheck()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw |
                     ControlStyles.SupportsTransparentBackColor, true);
            AutoSize = false;
            BackColor = Color.Transparent;
            Cursor = Cursors.Hand;
        }

        protected override void OnMouseEnter(EventArgs e) { _hover = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { _hover = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnCheckedChanged(EventArgs e) { Invalidate(); base.OnCheckedChanged(e); }
        protected override void OnEnabledChanged(EventArgs e) { Invalidate(); base.OnEnabledChanged(e); }

        protected override void OnPaint(PaintEventArgs pevent)
        {
            Graphics g = pevent.Graphics;
            g.Clear(Parent != null ? Parent.BackColor : Theme.Card);
            g.SmoothingMode = SmoothingMode.AntiAlias;

            int box = 16;
            int bx = 1;
            int by = (Height - box) / 2;
            Rectangle br = new Rectangle(bx, by, box, box);
            using (GraphicsPath path = Theme.Rounded(br, 4))
            {
                if (Checked)
                {
                    Color cb = Enabled ? (_hover ? Theme.AccentHover : Theme.Accent) : Theme.DisabledText;
                    using (SolidBrush b = new SolidBrush(cb)) g.FillPath(b, path);
                    using (Pen cp = new Pen(Color.FromArgb(0x14, 0x16, 0x1C), 2f))
                    {
                        cp.StartCap = LineCap.Round;
                        cp.EndCap = LineCap.Round;
                        cp.LineJoin = LineJoin.Round;
                        g.DrawLines(cp, new Point[]
                        {
                            new Point(bx + 4, by + 8),
                            new Point(bx + 7, by + 11),
                            new Point(bx + 12, by + 5)
                        });
                    }
                }
                else
                {
                    Color cb = Enabled ? (_hover ? Color.FromArgb(0x2E, 0x35, 0x47) : Theme.InputBg) : Theme.DisabledFill;
                    using (SolidBrush b = new SolidBrush(cb)) g.FillPath(b, path);
                    using (Pen bp = new Pen(Enabled ? Color.FromArgb(0x5A, 0x64, 0x7D) : Theme.CardBorder, 1f))
                        g.DrawPath(bp, path);
                }
            }

            Color fore = Enabled ? ForeColor : Theme.DisabledText;
            Rectangle tr = new Rectangle(bx + box + 8, 0, Width - (bx + box + 8), Height);
            TextRenderer.DrawText(g, Text ?? "", Font, tr, fore,
                TextFormatFlags.VerticalCenter | TextFormatFlags.Left | TextFormatFlags.NoPrefix |
                TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis);
        }
    }

    internal class DarkCombo : ComboBox
    {
        private const int WM_PAINT = 0x000F;
        private bool _hover;

        public DarkCombo()
        {
            DrawMode = DrawMode.OwnerDrawFixed;
            DropDownStyle = ComboBoxStyle.DropDownList;
            FlatStyle = FlatStyle.Flat;
            BackColor = Theme.InputBg;
            ForeColor = Theme.Text;
            ItemHeight = 20;
            Font = new Font("Segoe UI", 9f);
            Cursor = Cursors.Hand;
        }

        protected override void OnMouseEnter(EventArgs e) { _hover = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { _hover = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnSelectedIndexChanged(EventArgs e) { Invalidate(); base.OnSelectedIndexChanged(e); }
        protected override void OnEnabledChanged(EventArgs e) { Invalidate(); base.OnEnabledChanged(e); }

        protected override void WndProc(ref Message m)
        {
            base.WndProc(ref m);
            if (m.Msg == WM_PAINT)
            {
                try
                {
                    using (Graphics g = Graphics.FromHwnd(Handle))
                    {
                        g.SmoothingMode = SmoothingMode.AntiAlias;
                        Rectangle r = new Rectangle(0, 0, Width, Height);
                        using (SolidBrush b = new SolidBrush(Enabled ? BackColor : Theme.DisabledFill))
                            g.FillRectangle(b, r);
                        using (Pen p = new Pen(Enabled && _hover ? Color.FromArgb(0x5A, 0x64, 0x7D) : Theme.CardBorder, 1f))
                            g.DrawRectangle(p, 0, 0, Width - 1, Height - 1);

                        string text = SelectedIndex >= 0 ? GetItemText(Items[SelectedIndex]) : "";
                        Color fore = Enabled ? ForeColor : Theme.DisabledText;
                        Rectangle tr = new Rectangle(8, 0, Width - 30, Height);
                        TextRenderer.DrawText(g, text, Font, tr, fore,
                            TextFormatFlags.VerticalCenter | TextFormatFlags.Left | TextFormatFlags.NoPrefix |
                            TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis);

                        int cx = Width - 14;
                        int cy = Height / 2;
                        using (Pen pen = new Pen(Enabled ? Color.FromArgb(0xC0, 0xC8, 0xDA) : Theme.DisabledText, 1.6f))
                        {
                            pen.StartCap = LineCap.Round;
                            pen.EndCap = LineCap.Round;
                            g.DrawLines(pen, new Point[]
                            {
                                new Point(cx - 4, cy - 2),
                                new Point(cx, cy + 2),
                                new Point(cx + 4, cy - 2)
                            });
                        }
                    }
                }
                catch { }
            }
        }

        protected override void OnDrawItem(DrawItemEventArgs e)
        {
            if (e.Index < 0) return;
            bool selected = (e.State & DrawItemState.Selected) == DrawItemState.Selected;
            Color bg = selected ? Color.FromArgb(0x3A, 0x42, 0x56) : Color.FromArgb(0x1C, 0x20, 0x2B);
            using (SolidBrush b = new SolidBrush(bg))
                e.Graphics.FillRectangle(b, e.Bounds);
            Rectangle tr = new Rectangle(e.Bounds.X + 7, e.Bounds.Y, e.Bounds.Width - 8, e.Bounds.Height);
            TextRenderer.DrawText(e.Graphics, GetItemText(Items[e.Index]), Font, tr, Theme.Text,
                TextFormatFlags.VerticalCenter | TextFormatFlags.Left | TextFormatFlags.NoPrefix |
                TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis);
        }
    }

    internal class TabButton : Control
    {
        public bool Active;
        private bool _hover;

        public TabButton()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw |
                     ControlStyles.SupportsTransparentBackColor, true);
            BackColor = Color.Transparent;
            Cursor = Cursors.Hand;
            Font = new Font("Segoe UI", 9.25f, FontStyle.Bold);
        }

        protected override void OnMouseEnter(EventArgs e) { _hover = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { _hover = false; Invalidate(); base.OnMouseLeave(e); }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.Clear(Parent != null ? Parent.BackColor : Theme.Bg);
            Color fore = Active ? Theme.Accent : (_hover ? Theme.Text : Theme.Muted);
            Rectangle tr = new Rectangle(0, 0, Width, Height - 4);
            TextRenderer.DrawText(g, Text ?? "", Font, tr, fore,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix |
                TextFormatFlags.SingleLine);
            if (Active)
            {
                using (SolidBrush b = new SolidBrush(Theme.Accent))
                    g.FillRectangle(b, 8, Height - 3, Width - 16, 3);
            }
        }
    }

    internal class MainForm : Form
    {
        private const string AppTitle = "Fullmetal Alchemist 3 \u2014 Recomp Launcher";
        private const string ExeRel = @"build\game_r5900\ps2x_build\ps2xRuntime\ps2EntryRunner.exe";

        [DllImport("dwmapi.dll")]
        private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);

        private string _launcherDir;
        private string _repoRoot;
        private string _exePath;
        private string _elfPath;
        private string _padPath;
        private string _inputMapPath;
        private string _discPath;
        private string _textPatchPath;
        private string _modDirPath;
        private string _patchFilePath;
        private string _logsDir;
        private string _gitInfo = "unavailable";

        private PictureBox _logo;
        private TabButton[] _tabs;
        private Panel[] _pages;
        private CardPanel _previewCard;
        private TextBox _txtEnvPreview;

        private Label[] _tileState;
        private Label[] _tileFile;
        private FlatButton[] _tileBtn;

        private FlatButton _btnPlay;
        private FlatButton _btnStop;
        private Label _lblStatus;
        private TextBox _txtLog;
        private Label _lblLogHint;
        private FlatCheck _chkShowLog;

        private DarkCombo _cboWindow;
        private FlatCheck _chkFullscreen;
        private DarkCombo _cboFilter;
        private DarkCombo _cboAspect;
        private DarkCombo _cboTex;
        private DarkCombo _cboUpscaler;
        private FlatCheck _chkAspectWide;
        private FlatCheck _chkHud;
        private TextBox _txtPadPath;
        private TextBox _txtInputMapPath;
        private FlatCheck _chkUncapped;
        private FlatCheck _chkTextPatch;
        private TextBox _txtTextPatchPath;
        private FlatCheck _chkMods;
        private TextBox _txtModDir;
        private TextBox _txtPatchFile;
        private FlatCheck _chkPatchVerify;
        private FlatCheck _chkModTrace;
        private FlatCheck _chkIopRpcTrace;
        private TextBox _txtStatePath;
        private TextBox _txtQuickSavePath;
        private FlatCheck _chkSaveAtTick;
        private TextBox _txtSaveTick;
        private FlatCheck _chkLoadState;
        private FlatCheck _chkMinimal;
        private FlatCheck _chkForceMenu;
        private FlatCheck _chkForce154;
        private FlatCheck _chkDisableFix;
        private FlatCheck _chkSceneWatch;
        private FlatCheck _chkVu1Trace;
        private FlatCheck _chkVif1Trace;

        private Label _lblAboutRepo;
        private Label _lblAboutCommit;
        private Label _lblAboutLogs;
        private Label[] _aboutPathVals;

        private Label _lblBuildPath;
        private Label _lblBuildMeta;
        private Label _lblLastRun;

        private ToolTip _tips;
        private System.Windows.Forms.Timer _timer;
        private bool _uiReady;

        private Process _proc;
        private bool _running;
        private Stopwatch _sw;
        private readonly object _logLock = new object();
        private Queue<LogEntry> _pending = new Queue<LogEntry>();
        private List<string> _logLines = new List<string>();
        private int _dropped;
        private StreamWriter _outWriter;
        private StreamWriter _errWriter;
        private bool _writersOpen;
        private const int MaxLogLines = 200;
        private const int MaxPending = 4000;

        private struct LogEntry
        {
            public string Line;
            public bool IsErr;
        }

        public MainForm()
        {
            _launcherDir = Path.GetDirectoryName(Application.ExecutablePath);
            _logsDir = Path.Combine(_launcherDir, "logs");
            _sw = new Stopwatch();

            _tips = new ToolTip();
            _tips.AutoPopDelay = 12000;
            _tips.InitialDelay = 300;
            _tips.ReshowDelay = 100;

            BuildUi();
            DetectAndLoad();
            _uiReady = true;
            RefreshPaths();
            UpdateForcedControls();
            UpdateSavestateControls();
            UpdateModsControls();
            UpdateLogVisibility();
            UpdateEnvPreview();
            ShowTab(0);

            _timer = new System.Windows.Forms.Timer();
            _timer.Interval = 100;
            _timer.Tick += OnTimerTick;
            _timer.Start();

            FormClosing += OnFormClosing;
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            try
            {
                // .NET Framework 4.x reports 6.x without an app manifest, so call DWM directly.
                int on = 1;
                DwmSetWindowAttribute(Handle, 20, ref on, sizeof(int));
                DwmSetWindowAttribute(Handle, 19, ref on, sizeof(int));
            }
            catch { }
        }

        // ------------------------------------------------------------------ UI

        private void BuildUi()
        {
            SuspendLayout();
            Text = AppTitle;
            Font = new Font("Segoe UI", 9f);
            ClientSize = new Size(940, 680);
            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Theme.Bg;
            ForeColor = Theme.Text;
            AutoScaleMode = AutoScaleMode.None;
            DoubleBuffered = true;
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

            // ---- hero banner
            Panel hero = new Panel();
            hero.Location = new Point(0, 0);
            hero.Size = new Size(940, 150);
            hero.BackColor = Theme.HeaderBg;
            hero.Paint += delegate(object s, PaintEventArgs e)
            {
                using (SolidBrush b = new SolidBrush(Theme.Accent))
                    e.Graphics.FillRectangle(b, 0, hero.Height - 2, hero.Width, 2);
            };
            Controls.Add(hero);

            _logo = new PictureBox();
            _logo.Location = new Point(24, 16);
            _logo.Size = new Size(210, 118);
            _logo.SizeMode = PictureBoxSizeMode.CenterImage;
            _logo.BackColor = Theme.HeaderBg;
            hero.Controls.Add(_logo);

            Label lblKicker = new Label();
            lblKicker.AutoSize = true;
            lblKicker.Text = "FMA3  \u00B7  RECOMP LAUNCHER";
            lblKicker.Font = new Font("Segoe UI", 8f, FontStyle.Bold);
            lblKicker.ForeColor = Theme.Accent;
            lblKicker.BackColor = Theme.HeaderBg;
            lblKicker.Location = new Point(262, 22);
            hero.Controls.Add(lblKicker);

            Label lblTitle = new Label();
            lblTitle.AutoSize = true;
            lblTitle.Text = "Fullmetal Alchemist 3 \u2014 Recomp";
            lblTitle.Font = new Font("Segoe UI", 21f, FontStyle.Bold);
            lblTitle.ForeColor = Theme.Text;
            lblTitle.BackColor = Theme.HeaderBg;
            lblTitle.Location = new Point(260, 40);
            hero.Controls.Add(lblTitle);

            Label lblSub = new Label();
            lblSub.AutoSize = true;
            lblSub.Text = "A native PS2 static recompilation of SLPM_660.73 \u2014 built on your PC, run from your own copy of the game.";
            lblSub.Font = new Font("Segoe UI", 9.25f);
            lblSub.ForeColor = Theme.Muted;
            lblSub.BackColor = Theme.HeaderBg;
            lblSub.Location = new Point(264, 92);
            hero.Controls.Add(lblSub);

            // ---- tab strip
            Panel tabsBar = new Panel();
            tabsBar.Location = new Point(0, 150);
            tabsBar.Size = new Size(940, 42);
            tabsBar.BackColor = Theme.Bg;
            tabsBar.Paint += delegate(object s, PaintEventArgs e)
            {
                using (Pen p = new Pen(Theme.CardBorder, 1f))
                    e.Graphics.DrawLine(p, 0, tabsBar.Height - 1, tabsBar.Width, tabsBar.Height - 1);
            };
            Controls.Add(tabsBar);

            string[] tabNames = new string[] { "Play", "Display", "Input", "Saves", "Mods & Patches", "Advanced", "About" };
            _tabs = new TabButton[tabNames.Length];
            int tx = 18;
            for (int i = 0; i < tabNames.Length; i++)
            {
                TabButton tb = new TabButton();
                tb.Text = tabNames[i];
                tb.Size = new Size(Math.Max(78, TextRenderer.MeasureText(tabNames[i], tb.Font).Width + 34), 40);
                tb.Location = new Point(tx, 0);
                int tabIndex = i;
                tb.Click += delegate { ShowTab(tabIndex); };
                _tabs[i] = tb;
                tabsBar.Controls.Add(tb);
                tx += tb.Width + 2;
            }

            // ---- pages
            _pages = new Panel[tabNames.Length];
            for (int i = 0; i < _pages.Length; i++)
            {
                Panel pg = new Panel();
                pg.Location = new Point(0, 192);
                pg.Size = new Size(940, 420);
                pg.BackColor = Theme.Bg;
                _pages[i] = pg;
                Controls.Add(pg);
            }

            BuildPlayPage(_pages[0]);
            BuildDisplayPage(_pages[1]);
            BuildInputPage(_pages[2]);
            BuildSavesPage(_pages[3]);
            BuildModsPage(_pages[4]);
            BuildAdvancedPage(_pages[5]);
            BuildAboutPage(_pages[6]);

            // ---- shared environment preview card (settings tabs)
            _previewCard = MakeCard(584, 204, 332, 396, "ENVIRONMENT PREVIEW");
            _txtEnvPreview = new TextBox();
            _txtEnvPreview.Location = new Point(14, 34);
            _txtEnvPreview.Size = new Size(304, 348);
            _txtEnvPreview.Multiline = true;
            _txtEnvPreview.ReadOnly = true;
            _txtEnvPreview.ScrollBars = ScrollBars.Vertical;
            _txtEnvPreview.BackColor = Theme.LogBg;
            _txtEnvPreview.ForeColor = Color.FromArgb(0xC7, 0xD0, 0xE0);
            _txtEnvPreview.BorderStyle = BorderStyle.None;
            _txtEnvPreview.Font = new Font("Consolas", 8f);
            _txtEnvPreview.WordWrap = true;
            _txtEnvPreview.TabStop = false;
            _previewCard.Controls.Add(_txtEnvPreview);
            Controls.Add(_previewCard);
            _previewCard.BringToFront();
            _tips.SetToolTip(_previewCard, "Read-only preview of the PS2X_* variables the next launch will set.");

            // ---- bottom YOUR BUILD strip
            Panel strip = new Panel();
            strip.Location = new Point(0, 612);
            strip.Size = new Size(940, 68);
            strip.BackColor = Theme.StripBg;
            strip.Paint += delegate(object s, PaintEventArgs e)
            {
                using (Pen p = new Pen(Theme.CardBorder, 1f))
                    e.Graphics.DrawLine(p, 0, 0, strip.Width, 0);
            };
            Controls.Add(strip);

            Label lblBuildTag = new Label();
            lblBuildTag.AutoSize = true;
            lblBuildTag.Text = "YOUR BUILD";
            lblBuildTag.Font = new Font("Segoe UI", 7.5f, FontStyle.Bold);
            lblBuildTag.ForeColor = Theme.Accent;
            lblBuildTag.BackColor = Theme.StripBg;
            lblBuildTag.Location = new Point(24, 8);
            strip.Controls.Add(lblBuildTag);

            _lblBuildPath = new Label();
            _lblBuildPath.AutoSize = false;
            _lblBuildPath.Location = new Point(24, 24);
            _lblBuildPath.Size = new Size(536, 18);
            _lblBuildPath.Font = new Font("Segoe UI", 8.5f, FontStyle.Bold);
            _lblBuildPath.ForeColor = Theme.Text;
            _lblBuildPath.BackColor = Theme.StripBg;
            _lblBuildPath.AutoEllipsis = true;
            strip.Controls.Add(_lblBuildPath);

            _lblBuildMeta = new Label();
            _lblBuildMeta.AutoSize = false;
            _lblBuildMeta.Location = new Point(24, 44);
            _lblBuildMeta.Size = new Size(536, 16);
            _lblBuildMeta.Font = new Font("Segoe UI", 7.75f);
            _lblBuildMeta.ForeColor = Theme.Muted;
            _lblBuildMeta.BackColor = Theme.StripBg;
            _lblBuildMeta.AutoEllipsis = true;
            strip.Controls.Add(_lblBuildMeta);

            Label lblLastTag = new Label();
            lblLastTag.AutoSize = true;
            lblLastTag.Text = "LAST RUN";
            lblLastTag.Font = new Font("Segoe UI", 7.5f, FontStyle.Bold);
            lblLastTag.ForeColor = Theme.Accent;
            lblLastTag.BackColor = Theme.StripBg;
            lblLastTag.Location = new Point(584, 8);
            strip.Controls.Add(lblLastTag);

            _lblLastRun = new Label();
            _lblLastRun.AutoSize = false;
            _lblLastRun.Location = new Point(584, 24);
            _lblLastRun.Size = new Size(332, 32);
            _lblLastRun.Font = new Font("Segoe UI", 8.5f);
            _lblLastRun.ForeColor = Theme.Muted;
            _lblLastRun.BackColor = Theme.StripBg;
            _lblLastRun.AutoEllipsis = true;
            _lblLastRun.Text = "Not run yet \u2014 press Play on the Play tab.";
            strip.Controls.Add(_lblLastRun);

            ResumeLayout(false);
        }

        private void BuildPlayPage(Panel page)
        {
            string[] tileTitles = new string[]
            {
                "RUNNER EXE", "GAME ELF \u00B7 SLPM_660.73", "PAD SCRIPT", "DISC IMAGE \u00B7 OPTIONAL"
            };
            string[] tileButtons = new string[] { "Choose file\u2026", "Choose file\u2026", "Choose file\u2026", "Choose file\u2026" };
            _tileState = new Label[4];
            _tileFile = new Label[4];
            _tileBtn = new FlatButton[4];
            for (int i = 0; i < 4; i++)
            {
                CardPanel tile = new CardPanel();
                tile.Location = new Point(24 + i * 226, 12);
                tile.Size = new Size(214, 112);
                page.Controls.Add(tile);

                Label lblT = new Label();
                lblT.AutoSize = false;
                lblT.Location = new Point(14, 10);
                lblT.Size = new Size(186, 15);
                lblT.Text = tileTitles[i];
                lblT.Font = new Font("Segoe UI", 7.25f, FontStyle.Bold);
                lblT.ForeColor = Theme.Accent;
                lblT.BackColor = Theme.Card;
                lblT.AutoEllipsis = true;
                tile.Controls.Add(lblT);

                Label lblS = new Label();
                lblS.AutoSize = false;
                lblS.Location = new Point(14, 27);
                lblS.Size = new Size(186, 24);
                lblS.Text = "\u2026";
                lblS.Font = new Font("Segoe UI", 11.5f, FontStyle.Bold);
                lblS.ForeColor = Theme.Text;
                lblS.BackColor = Theme.Card;
                lblS.AutoEllipsis = true;
                tile.Controls.Add(lblS);
                _tileState[i] = lblS;

                Label lblF = new Label();
                lblF.AutoSize = false;
                lblF.Location = new Point(14, 54);
                lblF.Size = new Size(186, 16);
                lblF.Text = "\u2014";
                lblF.Font = new Font("Segoe UI", 7.75f);
                lblF.ForeColor = Theme.Muted;
                lblF.BackColor = Theme.Card;
                lblF.AutoEllipsis = true;
                tile.Controls.Add(lblF);
                _tileFile[i] = lblF;

                FlatButton btn = new FlatButton();
                btn.Location = new Point(14, 78);
                btn.Size = new Size(116, 24);
                btn.Text = tileButtons[i];
                btn.Font = new Font("Segoe UI", 8f, FontStyle.Bold);
                btn.ForeColor = Theme.Text;
                btn.FillColor = Theme.SecondaryFill;
                btn.HoverColor = Theme.SecondaryHover;
                btn.PressColor = Theme.SecondaryPress;
                btn.BorderColor = Theme.InputBorder;
                btn.CornerRadius = 6;
                int which = i;
                btn.Click += delegate { BrowseTile(which); };
                tile.Controls.Add(btn);
                _tileBtn[i] = btn;
            }

            // Play card
            CardPanel cardPlay = MakeCard(24, 138, 560, 268, "PLAY");
            page.Controls.Add(cardPlay);

            _btnPlay = new FlatButton();
            _btnPlay.Location = new Point(20, 42);
            _btnPlay.Size = new Size(520, 64);
            _btnPlay.Text = "Play";
            _btnPlay.Font = new Font("Segoe UI", 16f, FontStyle.Bold);
            _btnPlay.ForeColor = Color.FromArgb(0x14, 0x16, 0x1C);
            _btnPlay.FillColor = Theme.Accent;
            _btnPlay.HoverColor = Theme.AccentHover;
            _btnPlay.PressColor = Theme.AccentPress;
            _btnPlay.BorderColor = Color.Transparent;
            _btnPlay.CornerRadius = 10;
            _btnPlay.Glyph = 1;
            _btnPlay.Click += delegate { LaunchGame(); };
            cardPlay.Controls.Add(_btnPlay);

            _btnStop = new FlatButton();
            _btnStop.Location = new Point(20, 122);
            _btnStop.Size = new Size(120, 32);
            _btnStop.Text = "Stop";
            _btnStop.Font = new Font("Segoe UI", 9f, FontStyle.Bold);
            _btnStop.ForeColor = Theme.Text;
            _btnStop.FillColor = Theme.SecondaryFill;
            _btnStop.HoverColor = Theme.SecondaryHover;
            _btnStop.PressColor = Theme.SecondaryPress;
            _btnStop.BorderColor = Theme.InputBorder;
            _btnStop.Glyph = 2;
            _btnStop.Enabled = false;
            _btnStop.Click += delegate { StopGame(); };
            cardPlay.Controls.Add(_btnStop);

            _lblStatus = new Label();
            _lblStatus.AutoSize = false;
            _lblStatus.Location = new Point(152, 122);
            _lblStatus.Size = new Size(388, 32);
            _lblStatus.TextAlign = ContentAlignment.MiddleLeft;
            _lblStatus.Font = new Font("Segoe UI", 9f, FontStyle.Bold);
            _lblStatus.ForeColor = Theme.Text;
            _lblStatus.BackColor = Theme.Card;
            _lblStatus.AutoEllipsis = true;
            _lblStatus.Text = "\u25CF  Ready";
            cardPlay.Controls.Add(_lblStatus);

            Label lblHow = new Label();
            lblHow.AutoSize = false;
            lblHow.Location = new Point(20, 170);
            lblHow.Size = new Size(520, 78);
            lblHow.Text = "How it works: the launcher starts ps2EntryRunner.exe inside the game folder, passes SLPM_660.73 and sets the minimal 3D recipe environment (\u201cUse minimal working recipe\u201d on the Advanced tab). Stdout and stderr are written to launcher\\logs\\run_*.out / .err and the newest lines appear in LIVE LOG.";
            lblHow.Font = new Font("Segoe UI", 8.25f);
            lblHow.ForeColor = Theme.Muted;
            lblHow.BackColor = Theme.Card;
            cardPlay.Controls.Add(lblHow);

            // Live log card
            CardPanel cardLog = MakeCard(596, 138, 320, 268, "LIVE LOG");
            page.Controls.Add(cardLog);

            _chkShowLog = MakeCheck("Show tail", 204, 7, 102, 22);
            _chkShowLog.Checked = true;
            _chkShowLog.Font = new Font("Segoe UI", 8f);
            _chkShowLog.CheckedChanged += delegate { UpdateLogVisibility(); };
            cardLog.Controls.Add(_chkShowLog);
            _tips.SetToolTip(_chkShowLog, "Show the last 200 lines of runner output here. Output is always written to launcher\\logs\\run_*.out/.err.");

            _txtLog = new TextBox();
            _txtLog.Location = new Point(14, 32);
            _txtLog.Size = new Size(292, 222);
            _txtLog.Multiline = true;
            _txtLog.ReadOnly = true;
            _txtLog.ScrollBars = ScrollBars.None;
            _txtLog.BackColor = Theme.LogBg;
            _txtLog.ForeColor = Color.FromArgb(0xC7, 0xD0, 0xE0);
            _txtLog.BorderStyle = BorderStyle.None;
            _txtLog.Font = new Font("Consolas", 7.75f);
            _txtLog.WordWrap = true;
            _txtLog.TabStop = false;
            cardLog.Controls.Add(_txtLog);

            _lblLogHint = new Label();
            _lblLogHint.AutoSize = false;
            _lblLogHint.Location = new Point(14, 32);
            _lblLogHint.Size = new Size(292, 222);
            _lblLogHint.BackColor = Theme.LogBg;
            _lblLogHint.ForeColor = Theme.Muted;
            _lblLogHint.TextAlign = ContentAlignment.MiddleCenter;
            _lblLogHint.Font = new Font("Segoe UI", 8.5f);
            _lblLogHint.Text = "Log tail hidden \u2014 output still streams to launcher\\logs\\";
            _lblLogHint.Visible = false;
            cardLog.Controls.Add(_lblLogHint);
        }

        private void BuildDisplayPage(Panel page)
        {
            CardPanel card = MakeCard(24, 12, 548, 396, "DISPLAY");
            page.Controls.Add(card);

            card.Controls.Add(MakeFieldLabel("Window size", 24, 44, 150));
            _cboWindow = MakeCombo(184, 42, 260);
            _cboWindow.Items.AddRange(new object[] { "Default (640x448)", "1280x896", "1920x1080" });
            _cboWindow.SelectedIndex = 0;
            _cboWindow.SelectedIndexChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_cboWindow);
            _tips.SetToolTip(_cboWindow, "PS2X_WINDOW \u2014 requested window/render size. Default keeps 640x448. Runtime-optional: ignored by builds that do not read it.");

            card.Controls.Add(MakeFieldLabel("Fullscreen", 24, 80, 150));
            _chkFullscreen = MakeCheck("Fullscreen enabled", 184, 79, 260, 22);
            _chkFullscreen.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkFullscreen);
            _tips.SetToolTip(_chkFullscreen, "PS2X_FULLSCREEN=1 \u2014 borderless fullscreen. Runtime-optional.");

            Label lblF11 = MakeHintLabel("F11 toggles fullscreen in-game.", 184, 102, 260, 16);
            card.Controls.Add(lblF11);

            card.Controls.Add(MakeFieldLabel("Present filter", 24, 132, 150));
            _cboFilter = MakeCombo(184, 130, 260);
            _cboFilter.Items.AddRange(new object[] { "Default", "Linear", "Nearest" });
            _cboFilter.SelectedIndex = 0;
            _cboFilter.SelectedIndexChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_cboFilter);
            _tips.SetToolTip(_cboFilter, "PS2X_FILTER=linear|nearest \u2014 output present filter. Runtime-optional.");

            card.Controls.Add(MakeFieldLabel("Texture filter", 24, 170, 150));
            _cboTex = MakeCombo(184, 168, 260);
            _cboTex.Items.AddRange(new object[] { "Default", "Linear", "Nearest" });
            _cboTex.SelectedIndex = 0;
            _cboTex.SelectedIndexChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_cboTex);
            _tips.SetToolTip(_cboTex, "PS2X_TEX_FILTER=linear|nearest \u2014 texture sampling filter. Runtime-optional.");

            card.Controls.Add(MakeFieldLabel("Upscaler", 24, 208, 150));
            _cboUpscaler = MakeCombo(184, 206, 260);
            _cboUpscaler.Items.AddRange(new object[] { "Default", "Nearest", "Linear", "FSR", "EASU", "Integer" });
            _cboUpscaler.SelectedIndex = 0;
            _cboUpscaler.SelectedIndexChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_cboUpscaler);
            _tips.SetToolTip(_cboUpscaler, "PS2X_UPSCALER=nearest|linear|fsr|easu|integer \u2014 output upscaler. Default sends nothing. Runtime-optional.");

            card.Controls.Add(MakeFieldLabel("Aspect", 24, 246, 150));
            _cboAspect = MakeCombo(184, 244, 260);
            _cboAspect.Items.AddRange(new object[] { "4:3 native", "16:9 stretched" });
            _cboAspect.SelectedIndex = 0;
            _cboAspect.SelectedIndexChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_cboAspect);
            _tips.SetToolTip(_cboAspect, "PS2X_ASPECT=16:9 \u2014 16:9 stretches the 4:3 frame; default is native 4:3. Runtime-optional.");

            _chkAspectWide = MakeCheck("True 16:9 widescreen (3D)", 184, 274, 300, 22);
            _chkAspectWide.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkAspectWide);
            _tips.SetToolTip(_chkAspectWide, "PS2X_ASPECT_WIDE=1 \u2014 true 16:9 3D widescreen projection (wider frustum). Pair with Aspect 16:9. Runtime-optional.");

            _chkHud = MakeCheck("HUD enabled", 184, 298, 300, 22);
            _chkHud.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkHud);
            _tips.SetToolTip(_chkHud, "PS2X_HUD=1 \u2014 HUD toggle for the runtime. Runtime-optional.");

            Label lblNote = MakeHintLabel("These map to PS2X_WINDOW, PS2X_FULLSCREEN, PS2X_FILTER, PS2X_TEX_FILTER, PS2X_UPSCALER, PS2X_ASPECT, PS2X_ASPECT_WIDE and PS2X_HUD. Runtime-optional: they are passed on launch and harmless when the runner build does not consume them yet. The env preview on the right updates live.", 24, 330, 500, 56);
            card.Controls.Add(lblNote);
        }

        private void BuildInputPage(Panel page)
        {
            CardPanel card = MakeCard(24, 12, 548, 396, "INPUT");
            page.Controls.Add(card);

            card.Controls.Add(MakeFieldLabel("Pad script", 24, 44, 150));
            _txtPadPath = MakeTextBox(184, 42, 232, 24);
            _txtPadPath.TextChanged += delegate { _padPath = _txtPadPath.Text.Trim(); UpdatePathsUi(); OnOptionChanged(); };
            _tips.SetToolTip(_txtPadPath, "PS2X_PAD_SCRIPT_FILE \u2014 full path to the pad script (default: pad_script_extended3.txt in the repo root).");
            card.Controls.Add(_txtPadPath);

            FlatButton btnPad = MakeSecondaryButton("Choose file\u2026", 424, 41, 104, 28);
            btnPad.Click += delegate { BrowsePad(); };
            card.Controls.Add(btnPad);

            Label lblPath = MakeHintLabel("Default: <repo>\\pad_script_extended3.txt", 184, 66, 360, 16);
            card.Controls.Add(lblPath);

            card.Controls.Add(MakeFieldLabel("Input map (.ini)", 24, 104, 150));
            _txtInputMapPath = MakeTextBox(184, 102, 232, 24);
            _txtInputMapPath.TextChanged += delegate { _inputMapPath = _txtInputMapPath.Text.Trim(); OnOptionChanged(); };
            _tips.SetToolTip(_txtInputMapPath, "PS2X_INPUT_MAP \u2014 optional keyboard/gamepad remap .ini (see config\\input.example.ini). Leave empty for built-in controls.");
            card.Controls.Add(_txtInputMapPath);

            FlatButton btnMap = MakeSecondaryButton("Choose file\u2026", 424, 101, 104, 28);
            btnMap.Click += delegate { BrowseInputMap(); };
            card.Controls.Add(btnMap);

            Label lblMapHint = MakeHintLabel("Optional remap file, e.g. config\\input.example.ini", 184, 126, 360, 16);
            card.Controls.Add(lblMapHint);

            _chkUncapped = MakeCheck("Uncapped FPS", 24, 160, 220, 22);
            _chkUncapped.Checked = true;
            _chkUncapped.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkUncapped);
            _tips.SetToolTip(_chkUncapped, "PS2X_UNCAPPED_FPS=1 \u2014 run as fast as possible instead of the 60 Hz cap. Part of the minimal 3D recipe; leave on for normal runs.");

            Label lblHint = MakeHintLabel("Uncapped FPS removes the 60 Hz frame cap (PS2X_UNCAPPED_FPS=1). It is part of the minimal working recipe \u2014 leave it on for normal runs. The pad script feeds scripted controller input to the game; the input map remaps keyboard/gamepad buttons via PS2X_INPUT_MAP.", 24, 194, 500, 72);
            card.Controls.Add(lblHint);
        }

        private void BuildSavesPage(Panel page)
        {
            CardPanel card = MakeCard(24, 12, 548, 396, "SAVESTATE");
            page.Controls.Add(card);

            card.Controls.Add(MakeFieldLabel("Save file (.bin)", 24, 48, 132));
            _txtStatePath = MakeTextBox(160, 46, 240, 24);
            _txtStatePath.TextChanged += delegate { OnOptionChanged(); };
            _tips.SetToolTip(_txtStatePath, "Savestate .bin path. Used for saving at a tick and/or loading on launch.");
            card.Controls.Add(_txtStatePath);

            FlatButton btnState = MakeSecondaryButton("Choose file\u2026", 410, 45, 118, 28);
            btnState.Click += delegate { BrowseState(); };
            card.Controls.Add(btnState);

            _chkSaveAtTick = MakeCheck("Save at tick", 24, 92, 140, 22);
            _chkSaveAtTick.CheckedChanged += delegate { UpdateSavestateControls(); OnOptionChanged(); };
            card.Controls.Add(_chkSaveAtTick);

            _txtSaveTick = MakeTextBox(168, 92, 110, 24);
            _txtSaveTick.Text = "200000";
            _txtSaveTick.TextAlign = HorizontalAlignment.Center;
            _txtSaveTick.KeyPress += OnTickKeyPress;
            _txtSaveTick.TextChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_txtSaveTick);

            Label lblTickHint = MakeHintLabel("EE VSync tick (e.g. 200000)", 290, 96, 230, 18);
            card.Controls.Add(lblTickHint);

            _chkLoadState = MakeCheck("Load savestate on launch", 24, 128, 300, 22);
            _chkLoadState.CheckedChanged += delegate { UpdateSavestateControls(); OnOptionChanged(); };
            card.Controls.Add(_chkLoadState);

            Label lblHint = MakeHintLabel("Save at tick sets PS2X_SAVE_STATE_AT_TICK and PS2X_SAVE_STATE_PATH, then exits when the tick is reached (PS2X_SAVE_STATE_EXIT=1). An empty path defaults to launcher\\savestate_<tick>.bin. Load restores the .bin via PS2X_LOAD_STATE.", 24, 168, 500, 60);
            card.Controls.Add(lblHint);

            card.Controls.Add(MakeFieldLabel("Quick save (.bin)", 24, 244, 132));
            _txtQuickSavePath = MakeTextBox(160, 242, 240, 24);
            _txtQuickSavePath.TextChanged += delegate { OnOptionChanged(); };
            _tips.SetToolTip(_txtQuickSavePath, "PS2X_QUICKSAVE_PATH \u2014 optional quick save/load slot (F5 saves, F9 loads). Empty uses <runner exe dir>\\savestate_slot1.bin.");
            card.Controls.Add(_txtQuickSavePath);

            FlatButton btnQuickState = MakeSecondaryButton("Choose file\u2026", 410, 241, 118, 28);
            btnQuickState.Click += delegate { BrowseQuickSave(); };
            card.Controls.Add(btnQuickState);

            Label lblQuickHint = MakeHintLabel("F5 quick save / F9 quick load. Leave empty for <runner exe dir>\\savestate_slot1.bin; set to pass PS2X_QUICKSAVE_PATH.", 24, 274, 500, 40);
            card.Controls.Add(lblQuickHint);
        }

        private void BuildModsPage(Panel page)
        {
            CardPanel card = MakeCard(24, 12, 548, 396, "MODS + PATCHES");
            page.Controls.Add(card);

            _chkTextPatch = MakeCheck("English translation (AGT text patch)", 24, 44, 340, 22);
            _chkTextPatch.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkTextPatch);
            _tips.SetToolTip(_chkTextPatch, "PS2X_TEXT_PATCH=<dir> \u2014 runtime English text patch using the AGT FMAKamiData directory (needs text_patch.bin). Enabled only when the directory exists.");

            _txtTextPatchPath = MakeTextBox(24, 72, 384, 24);
            _txtTextPatchPath.TextChanged += delegate { UpdateModsControls(); OnOptionChanged(); };
            _tips.SetToolTip(_txtTextPatchPath, "AGT data directory (default: <repo>\\tools\\ref\\AGT\\FMAKamiData).");
            card.Controls.Add(_txtTextPatchPath);

            FlatButton btnTextPatch = MakeSecondaryButton("Choose folder\u2026", 416, 71, 104, 28);
            btnTextPatch.Click += delegate { BrowseTextPatch(); };
            card.Controls.Add(btnTextPatch);

            Label lblTextHint = MakeHintLabel("Default: tools\\ref\\AGT\\FMAKamiData (toggle enabled when the folder exists; build text_patch.bin with tools\\translation_build_map.py).", 24, 98, 496, 18);
            card.Controls.Add(lblTextHint);

            _chkMods = MakeCheck("Mod overlay (PS2X_MODS=1)", 24, 130, 300, 22);
            _chkMods.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkMods);
            _tips.SetToolTip(_chkMods, "PS2X_MODS=1 \u2014 enable the runtime mod overlay.");

            _txtModDir = MakeTextBox(24, 158, 384, 24);
            _txtModDir.TextChanged += delegate { _modDirPath = _txtModDir.Text.Trim(); OnOptionChanged(); };
            _tips.SetToolTip(_txtModDir, "PS2X_MOD_DIR=<pack;...> \u2014 optional mod pack directories separated by ';'.");
            card.Controls.Add(_txtModDir);

            FlatButton btnModDir = MakeSecondaryButton("Add folder\u2026", 416, 157, 104, 28);
            btnModDir.Click += delegate { BrowseModDir(); };
            card.Controls.Add(btnModDir);

            Label lblModHint = MakeHintLabel("Optional mod pack folders, separated by ';' (PS2X_MOD_DIR).", 24, 184, 496, 18);
            card.Controls.Add(lblModHint);

            card.Controls.Add(MakeFieldLabel("Patch file (.pnach)", 24, 218, 150));
            _txtPatchFile = MakeTextBox(174, 216, 232, 24);
            _txtPatchFile.TextChanged += delegate { _patchFilePath = _txtPatchFile.Text.Trim(); OnOptionChanged(); };
            _tips.SetToolTip(_txtPatchFile, "PS2X_PATCH_FILE=<pnach> \u2014 leave empty to auto-load game\\patches.pnach if present.");
            card.Controls.Add(_txtPatchFile);

            FlatButton btnPatch = MakeSecondaryButton("Choose file\u2026", 416, 215, 104, 28);
            btnPatch.Click += delegate { BrowsePatchFile(); };
            card.Controls.Add(btnPatch);

            Label lblPatchHint = MakeHintLabel("Empty = auto-load game\\patches.pnach when present.", 174, 242, 346, 16);
            card.Controls.Add(lblPatchHint);

            _chkPatchVerify = MakeCheck("Verify patches", 24, 274, 150, 22);
            _chkPatchVerify.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkPatchVerify);
            _tips.SetToolTip(_chkPatchVerify, "PS2X_PATCH_VERIFY=1 \u2014 verify pnach entries before applying.");

            _chkModTrace = MakeCheck("Mod trace", 188, 274, 130, 22);
            _chkModTrace.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkModTrace);
            _tips.SetToolTip(_chkModTrace, "PS2X_MOD_TRACE=1 \u2014 diagnostic trace for mod overlay activity.");

            _chkIopRpcTrace = MakeCheck("IOP RPC trace", 330, 274, 150, 22);
            _chkIopRpcTrace.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkIopRpcTrace);
            _tips.SetToolTip(_chkIopRpcTrace, "PS2X_IOP_RPC_TRACE=1 \u2014 diagnostic trace for IOP RPC calls.");

            Label lblHint = MakeHintLabel("All mod and patch options are env-gated and off by default. English translation sets PS2X_TEXT_PATCH; the mod overlay sets PS2X_MODS=1 and PS2X_MOD_DIR; pnach patches use PS2X_PATCH_FILE and PS2X_PATCH_VERIFY=1.", 24, 306, 496, 64);
            card.Controls.Add(lblHint);
        }

        private void BuildAdvancedPage(Panel page)
        {
            CardPanel card = MakeCard(24, 12, 548, 396, "ADVANCED");
            page.Controls.Add(card);

            _chkMinimal = MakeCheck("Use minimal working recipe", 24, 46, 300, 22);
            _chkMinimal.Checked = true;
            _chkMinimal.CheckedChanged += delegate { UpdateForcedControls(); OnOptionChanged(); };
            card.Controls.Add(_chkMinimal);
            _tips.SetToolTip(_chkMinimal, "Forces the three A/B-tested recipe flags: PS2X_FORCE_MENU_CONFIRM=1, PS2X_FORCE_154E10_BIT8=1, PS2X_DISABLE_CONFIRM_PATH_FIX=1.");

            Label lblForced = new Label();
            lblForced.AutoSize = true;
            lblForced.Text = "RECIPE FLAGS (forced while minimal is on)";
            lblForced.Font = new Font("Segoe UI", 7.5f, FontStyle.Bold);
            lblForced.ForeColor = Theme.Accent;
            lblForced.BackColor = Theme.Card;
            lblForced.Location = new Point(24, 84);
            card.Controls.Add(lblForced);

            _chkForceMenu = MakeCheck("Force menu confirm", 24, 108, 250, 20);
            _chkForceMenu.Checked = true;
            _chkForceMenu.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkForceMenu);
            _tips.SetToolTip(_chkForceMenu, "PS2X_FORCE_MENU_CONFIRM=1");

            _chkForce154 = MakeCheck("Force 154E10 bit8", 24, 130, 250, 20);
            _chkForce154.Checked = true;
            _chkForce154.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkForce154);
            _tips.SetToolTip(_chkForce154, "PS2X_FORCE_154E10_BIT8=1");

            _chkDisableFix = MakeCheck("Disable confirm-path fix", 24, 152, 250, 20);
            _chkDisableFix.Checked = true;
            _chkDisableFix.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkDisableFix);
            _tips.SetToolTip(_chkDisableFix, "PS2X_DISABLE_CONFIRM_PATH_FIX=1");

            Label lblDiag = new Label();
            lblDiag.AutoSize = true;
            lblDiag.Text = "DIAGNOSTICS (runtime-optional)";
            lblDiag.Font = new Font("Segoe UI", 7.5f, FontStyle.Bold);
            lblDiag.ForeColor = Theme.Accent;
            lblDiag.BackColor = Theme.Card;
            lblDiag.Location = new Point(304, 84);
            card.Controls.Add(lblDiag);

            _chkSceneWatch = MakeCheck("Scene watch", 304, 108, 210, 20);
            _chkSceneWatch.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkSceneWatch);
            _tips.SetToolTip(_chkSceneWatch, "PS2X_SCENE_WATCH=1 \u2014 diagnostic trace (no cost when off).");

            _chkVu1Trace = MakeCheck("VU1 trace", 304, 130, 210, 20);
            _chkVu1Trace.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkVu1Trace);
            _tips.SetToolTip(_chkVu1Trace, "PS2X_VU1_TRACE=1 \u2014 diagnostic trace (no cost when off).");

            _chkVif1Trace = MakeCheck("VIF1 trace", 304, 152, 210, 20);
            _chkVif1Trace.CheckedChanged += delegate { OnOptionChanged(); };
            card.Controls.Add(_chkVif1Trace);
            _tips.SetToolTip(_chkVif1Trace, "PS2X_VIF1_TRACE=1 \u2014 diagnostic trace (no cost when off).");

            Label lblHint = MakeHintLabel("Diagnostics are env-gated and cost nothing when off (PS2X_SCENE_WATCH, PS2X_VU1_TRACE, PS2X_VIF1_TRACE). The minimal recipe forces PS2X_FORCE_MENU_CONFIRM=1, PS2X_FORCE_154E10_BIT8=1 and PS2X_DISABLE_CONFIRM_PATH_FIX=1; untick it to toggle the three individually.", 24, 196, 500, 84);
            card.Controls.Add(lblHint);
        }

        private void BuildAboutPage(Panel page)
        {
            CardPanel cardAbout = MakeCard(24, 12, 436, 396, "ABOUT & STATUS");
            page.Controls.Add(cardAbout);

            Label lblVer = new Label();
            lblVer.AutoSize = false;
            lblVer.Location = new Point(24, 44);
            lblVer.Size = new Size(390, 24);
            lblVer.Text = "Fullmetal Alchemist 3 \u2014 Recomp Launcher";
            lblVer.Font = new Font("Segoe UI", 11.5f, FontStyle.Bold);
            lblVer.ForeColor = Theme.Text;
            lblVer.BackColor = Theme.Card;
            cardAbout.Controls.Add(lblVer);

            Label lblDesc = MakeHintLabel("Single-file WinForms launcher \u00B7 .NET Framework 4.x \u00B7 v0.3", 24, 72, 390, 18);
            cardAbout.Controls.Add(lblDesc);

            cardAbout.Controls.Add(MakeTagLabel("REPOSITORY", 24, 108));
            _lblAboutRepo = new Label();
            _lblAboutRepo.AutoSize = false;
            _lblAboutRepo.Location = new Point(24, 126);
            _lblAboutRepo.Size = new Size(390, 20);
            _lblAboutRepo.Font = new Font("Segoe UI", 8.5f);
            _lblAboutRepo.ForeColor = Theme.Text;
            _lblAboutRepo.BackColor = Theme.Card;
            _lblAboutRepo.AutoEllipsis = true;
            cardAbout.Controls.Add(_lblAboutRepo);

            cardAbout.Controls.Add(MakeTagLabel("GIT COMMIT", 24, 162));
            _lblAboutCommit = new Label();
            _lblAboutCommit.AutoSize = false;
            _lblAboutCommit.Location = new Point(24, 180);
            _lblAboutCommit.Size = new Size(390, 20);
            _lblAboutCommit.Font = new Font("Segoe UI", 8.5f);
            _lblAboutCommit.ForeColor = Theme.Text;
            _lblAboutCommit.BackColor = Theme.Card;
            _lblAboutCommit.AutoEllipsis = true;
            cardAbout.Controls.Add(_lblAboutCommit);

            cardAbout.Controls.Add(MakeTagLabel("MINIMAL 3D RECIPE", 24, 218));
            Label lblRecipe = MakeHintLabel("PS2X_IRQ_THREAD_STACK=1, PS2X_SIF_IOP_STANDIN=1, PS2X_UNCAPPED_FPS=1, PS2X_PAD_SCRIPT_FILE, PS2X_FORCE_MENU_CONFIRM=1, PS2X_FORCE_154E10_BIT8=1, PS2X_DISABLE_CONFIRM_PATH_FIX=1.", 24, 236, 390, 60);
            cardAbout.Controls.Add(lblRecipe);

            cardAbout.Controls.Add(MakeTagLabel("VERSION", 24, 312));
            Label lblV = MakeHintLabel("Launcher v0.3 \u00B7 FMA3 recomp bundle \u00B7 SLPM_660.73", 24, 330, 390, 20);
            cardAbout.Controls.Add(lblV);

            CardPanel cardPaths = MakeCard(484, 12, 432, 396, "PATHS & LOGS");
            page.Controls.Add(cardPaths);

            string[] tags = new string[] { "RUNNER EXE", "GAME ELF", "PAD SCRIPT", "DISC IMAGE" };
            _aboutPathVals = new Label[4];
            for (int i = 0; i < 4; i++)
            {
                cardPaths.Controls.Add(MakeTagLabel(tags[i], 24, 40 + i * 42));
                Label v = new Label();
                v.AutoSize = false;
                v.Location = new Point(24, 57 + i * 42);
                v.Size = new Size(388, 18);
                v.Font = new Font("Segoe UI", 8f);
                v.ForeColor = Theme.Text;
                v.BackColor = Theme.Card;
                v.AutoEllipsis = true;
                cardPaths.Controls.Add(v);
                _aboutPathVals[i] = v;
            }

            FlatButton btnLogs = MakeSecondaryButton("Open logs", 24, 222, 122, 30);
            btnLogs.Click += delegate { OpenFolder(_logsDir); };
            cardPaths.Controls.Add(btnLogs);

            FlatButton btnRepo = MakeSecondaryButton("Open repo", 154, 222, 122, 30);
            btnRepo.Click += delegate { OpenFolder(_repoRoot); };
            cardPaths.Controls.Add(btnRepo);

            FlatButton btnSaveLog = MakeSecondaryButton("Save log\u2026", 284, 222, 122, 30);
            btnSaveLog.Click += delegate { SaveLogAs(); };
            cardPaths.Controls.Add(btnSaveLog);

            cardPaths.Controls.Add(MakeTagLabel("LOG FOLDER", 24, 272));
            _lblAboutLogs = new Label();
            _lblAboutLogs.AutoSize = false;
            _lblAboutLogs.Location = new Point(24, 290);
            _lblAboutLogs.Size = new Size(388, 20);
            _lblAboutLogs.Font = new Font("Segoe UI", 8f);
            _lblAboutLogs.ForeColor = Theme.Muted;
            _lblAboutLogs.BackColor = Theme.Card;
            _lblAboutLogs.AutoEllipsis = true;
            cardPaths.Controls.Add(_lblAboutLogs);
        }

        // ------------------------------------------------------------- factories

        private FlatButton MakeSecondaryButton(string text, int x, int y, int w, int h)
        {
            FlatButton b = new FlatButton();
            b.Location = new Point(x, y);
            b.Size = new Size(w, h);
            b.Text = text;
            b.Font = new Font("Segoe UI", 8.25f, FontStyle.Bold);
            b.ForeColor = Theme.Text;
            b.FillColor = Theme.SecondaryFill;
            b.HoverColor = Theme.SecondaryHover;
            b.PressColor = Theme.SecondaryPress;
            b.BorderColor = Theme.InputBorder;
            b.CornerRadius = 6;
            return b;
        }

        private CardPanel MakeCard(int x, int y, int w, int h, string title)
        {
            CardPanel card = new CardPanel();
            card.Location = new Point(x, y);
            card.Size = new Size(w, h);
            Label lbl = new Label();
            lbl.AutoSize = true;
            lbl.Text = title;
            lbl.Font = new Font("Segoe UI", 8.25f, FontStyle.Bold);
            lbl.ForeColor = Theme.Accent;
            lbl.BackColor = Theme.Card;
            lbl.Location = new Point(16, 9);
            card.Controls.Add(lbl);
            return card;
        }

        private Label MakeFieldLabel(string text, int x, int y, int w)
        {
            Label l = new Label();
            l.AutoSize = false;
            l.Location = new Point(x, y);
            l.Size = new Size(w, 22);
            l.Text = text;
            l.Font = new Font("Segoe UI", 9f);
            l.ForeColor = Color.FromArgb(0xC8, 0xD0, 0xDF);
            l.BackColor = Theme.Card;
            l.TextAlign = ContentAlignment.MiddleLeft;
            return l;
        }

        private Label MakeHintLabel(string text, int x, int y, int w, int h)
        {
            Label l = new Label();
            l.AutoSize = false;
            l.Location = new Point(x, y);
            l.Size = new Size(w, h);
            l.Text = text;
            l.Font = new Font("Segoe UI", 8f);
            l.ForeColor = Theme.Muted;
            l.BackColor = Theme.Card;
            return l;
        }

        private Label MakeTagLabel(string text, int x, int y)
        {
            Label l = new Label();
            l.AutoSize = true;
            l.Text = text;
            l.Font = new Font("Segoe UI", 7.5f, FontStyle.Bold);
            l.ForeColor = Theme.Accent;
            l.BackColor = Theme.Card;
            l.Location = new Point(x, y);
            return l;
        }

        private TextBox MakeTextBox(int x, int y, int w, int h)
        {
            TextBox t = new TextBox();
            t.Location = new Point(x, y);
            t.Size = new Size(w, h);
            t.BorderStyle = BorderStyle.FixedSingle;
            t.BackColor = Theme.InputBg;
            t.ForeColor = Theme.Text;
            t.Font = new Font("Segoe UI", 9f);
            return t;
        }

        private FlatCheck MakeCheck(string text, int x, int y, int w, int h)
        {
            FlatCheck c = new FlatCheck();
            c.Location = new Point(x, y);
            c.Size = new Size(w, h);
            c.Text = text;
            c.Font = new Font("Segoe UI", 8.5f);
            c.ForeColor = Theme.Text;
            return c;
        }

        private DarkCombo MakeCombo(int x, int y, int w)
        {
            DarkCombo c = new DarkCombo();
            c.Location = new Point(x, y);
            c.Size = new Size(w, 26);
            return c;
        }

        public void SelectTab(int index)
        {
            ShowTab(index);
        }

        private void ShowTab(int index)
        {
            for (int i = 0; i < _pages.Length; i++)
            {
                _pages[i].Visible = (i == index);
                _tabs[i].Active = (i == index);
                _tabs[i].Invalidate();
            }
            _previewCard.Visible = (index >= 1 && index <= 5);
            if (index >= 1 && index <= 5) _previewCard.BringToFront();
            UpdateEnvPreview();
        }

        private void OnOptionChanged()
        {
            if (!_uiReady) return;
            UpdateEnvPreview();
        }
        // ------------------------------------------------------------- paths/settings

        private static bool IsRepoRoot(string dir)
        {
            if (string.IsNullOrEmpty(dir)) return false;
            try
            {
                if (File.Exists(Path.Combine(dir, @"tools\run_game.ps1"))) return true;
                if (File.Exists(Path.Combine(dir, "pad_script_extended3.txt"))) return true;
                if (Directory.Exists(Path.Combine(dir, "game"))) return true;
                if (Directory.Exists(Path.Combine(dir, @"build\game_r5900"))) return true;
                if (Directory.Exists(Path.Combine(dir, @"docs\media"))) return true;
                string git = Path.Combine(dir, ".git");
                if (Directory.Exists(git) || File.Exists(git)) return true;
            }
            catch { }
            return false;
        }

        private static string FindRepoRoot()
        {
            string[] starts = new string[]
            {
                Path.GetDirectoryName(Application.ExecutablePath),
                Environment.CurrentDirectory,
                AppDomain.CurrentDomain.BaseDirectory
            };
            foreach (string s in starts)
            {
                if (string.IsNullOrEmpty(s)) continue;
                DirectoryInfo d = null;
                try { d = new DirectoryInfo(s); } catch { }
                for (int i = 0; i < 10 && d != null; i++)
                {
                    if (IsRepoRoot(d.FullName)) return d.FullName;
                    d = d.Parent;
                }
            }
            return Path.GetDirectoryName(Application.ExecutablePath);
        }

        private static string FindOptionalDisc(string root)
        {
            try
            {
                string[] dirs = new string[] { root, Path.Combine(root, "disc") };
                foreach (string d in dirs)
                {
                    if (!Directory.Exists(d)) continue;
                    string[] iso = Directory.GetFiles(d, "*.iso");
                    if (iso.Length > 0) return iso[0];
                }
            }
            catch { }
            return "";
        }

        private void DetectAndLoad()
        {
            _repoRoot = FindRepoRoot();
            string defExe = Path.Combine(_repoRoot, ExeRel);
            string defElf = Path.Combine(_repoRoot, @"game\SLPM_660.73");
            string defPad = Path.Combine(_repoRoot, "pad_script_extended3.txt");
            string defDisc = FindOptionalDisc(_repoRoot);
            string defTextPatch = Path.Combine(_repoRoot, @"tools\ref\AGT\FMAKamiData");

            _exePath = defExe;
            _elfPath = defElf;
            _padPath = defPad;
            _inputMapPath = "";
            _discPath = defDisc;
            _textPatchPath = Directory.Exists(defTextPatch) ? defTextPatch : "";
            _modDirPath = "";
            _patchFilePath = "";
            _txtPadPath.Text = _padPath;
            _txtTextPatchPath.Text = _textPatchPath;

            string ini = Path.Combine(_launcherDir, "settings.ini");
            if (File.Exists(ini))
            {
                Dictionary<string, string> kv = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
                try
                {
                    foreach (string raw in File.ReadAllLines(ini))
                    {
                        string line = raw.Trim();
                        if (line.Length == 0 || line.StartsWith("#") || line.StartsWith(";")) continue;
                        int eq = line.IndexOf('=');
                        if (eq <= 0) continue;
                        kv[line.Substring(0, eq).Trim()] = line.Substring(eq + 1).Trim();
                    }
                }
                catch { }

                _exePath = PickSavedPath(kv, "exe", defExe, false);
                _elfPath = PickSavedPath(kv, "elf", defElf, false);
                _padPath = PickSavedPath(kv, "pad", defPad, false);
                _txtPadPath.Text = _padPath;
                _inputMapPath = PickSavedPath(kv, "input_map", "", false);
                _txtInputMapPath.Text = _inputMapPath;
                string savedDisc = Get(kv, "disc", "");
                _discPath = (savedDisc.Length > 0 && File.Exists(savedDisc)) ? savedDisc : defDisc;
                _txtStatePath.Text = Get(kv, "savestate", "");
                _txtQuickSavePath.Text = Get(kv, "quicksave", "");

                SetComboIndex(_cboWindow, Get(kv, "window", "0"));
                _chkFullscreen.Checked = Get(kv, "fullscreen", "0") == "1";
                SetComboIndex(_cboFilter, Get(kv, "filter", "0"));
                SetComboIndex(_cboAspect, Get(kv, "aspect", "0"));
                SetComboIndex(_cboTex, Get(kv, "texfilter", "0"));
                SetComboIndex(_cboUpscaler, Get(kv, "upscaler", "0"));
                _chkAspectWide.Checked = Get(kv, "aspect_wide", "0") == "1";
                _chkHud.Checked = Get(kv, "hud", "0") == "1";

                _textPatchPath = PickSavedPath(kv, "text_patch", defTextPatch, true);
                _txtTextPatchPath.Text = _textPatchPath;
                _chkTextPatch.Checked = Get(kv, "text_patch_enabled", "0") == "1" && Directory.Exists(_textPatchPath);
                _modDirPath = Get(kv, "mod_dir", "");
                _txtModDir.Text = _modDirPath;
                _chkMods.Checked = Get(kv, "mods", "0") == "1";
                _patchFilePath = Get(kv, "patch_file", "");
                _txtPatchFile.Text = _patchFilePath;
                _chkPatchVerify.Checked = Get(kv, "patch_verify", "0") == "1";
                _chkModTrace.Checked = Get(kv, "mod_trace", "0") == "1";
                _chkIopRpcTrace.Checked = Get(kv, "iop_rpc_trace", "0") == "1";
                _chkUncapped.Checked = Get(kv, "uncapped", "1") != "0";
                _chkSaveAtTick.Checked = Get(kv, "saveattick", "0") == "1";
                string tick = Get(kv, "savetick", "200000");
                if (tick.Length > 0) _txtSaveTick.Text = tick;
                _chkLoadState.Checked = Get(kv, "loadstate", "0") == "1";
                _chkMinimal.Checked = Get(kv, "minimal", "1") != "0";
                _chkForceMenu.Checked = Get(kv, "force_menu", "1") != "0";
                _chkForce154.Checked = Get(kv, "force_154e10", "1") != "0";
                _chkDisableFix.Checked = Get(kv, "disable_confirm_fix", "1") != "0";
                _chkSceneWatch.Checked = Get(kv, "scene_watch", "0") == "1";
                _chkVu1Trace.Checked = Get(kv, "vu1_trace", "0") == "1";
                _chkVif1Trace.Checked = Get(kv, "vif1_trace", "0") == "1";
                _chkShowLog.Checked = Get(kv, "show_log", "1") != "0";
            }

            // logo
            string[] logoCandidates = new string[]
            {
                Path.Combine(_repoRoot, @"docs\media\logo.png"),
                Path.Combine(_launcherDir, @"docs\media\logo.png"),
                Path.Combine(_launcherDir, @"..\docs\media\logo.png")
            };
            foreach (string lp in logoCandidates)
            {
                if (!File.Exists(lp)) continue;
                Bitmap bmp = LoadLogoKeyed(lp, 118);
                if (bmp != null)
                {
                    _logo.Image = bmp;
                    break;
                }
            }
            if (_logo.Image == null) _logo.Visible = false;

            // about info
            _lblAboutRepo.Text = _repoRoot;
            _tips.SetToolTip(_lblAboutRepo, _repoRoot);
            _gitInfo = ReadGitInfo(_repoRoot);
            _lblAboutCommit.Text = _gitInfo;
            _lblAboutLogs.Text = _logsDir;
            _tips.SetToolTip(_lblAboutLogs, _logsDir);
        }

        private static string ReadGitInfo(string root)
        {
            try
            {
                string branch = RunGit(root, "rev-parse --abbrev-ref HEAD");
                string hash = RunGit(root, "rev-parse --short HEAD");
                if (hash.Length > 0 && branch.Length > 0)
                {
                    string dirty = RunGit(root, "status --porcelain");
                    string suffix = dirty.Length > 0 ? " (local changes)" : "";
                    return branch + " @ " + hash + suffix;
                }
                if (hash.Length > 0) return hash;
            }
            catch { }
            return "git not available";
        }

        private static string RunGit(string root, string args)
        {
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo();
                psi.FileName = "git";
                psi.Arguments = "-C \"" + root + "\" " + args;
                psi.UseShellExecute = false;
                psi.CreateNoWindow = true;
                psi.RedirectStandardOutput = true;
                psi.RedirectStandardError = true;
                using (Process p = Process.Start(psi))
                {
                    string output = p.StandardOutput.ReadToEnd();
                    if (!p.WaitForExit(1500))
                    {
                        try { p.Kill(); } catch { }
                        return "";
                    }
                    return output.Trim();
                }
            }
            catch { return ""; }
        }

        private static string PickSavedPath(Dictionary<string, string> kv, string key, string def, bool directory)
        {
            string saved = Get(kv, key, "");
            bool savedOk = saved.Length > 0 && (directory ? Directory.Exists(saved) : File.Exists(saved));
            bool defOk = def.Length > 0 && (directory ? Directory.Exists(def) : File.Exists(def));
            if (saved.Length > 0 && (savedOk || !defOk)) return saved;
            return def;
        }

        private static string Get(Dictionary<string, string> kv, string key, string def)
        {
            string v;
            return kv.TryGetValue(key, out v) ? v : def;
        }

        private static void SetComboIndex(ComboBox cbo, string value)
        {
            int idx;
            if (int.TryParse(value, out idx) && idx >= 0 && idx < cbo.Items.Count) cbo.SelectedIndex = idx;
            else cbo.SelectedIndex = 0;
        }

        private static Bitmap LoadLogoKeyed(string path, int targetH)
        {
            try
            {
                using (Bitmap src = new Bitmap(path))
                {
                    int w = src.Width, h = src.Height;
                    Bitmap bmp = new Bitmap(w, h, PixelFormat.Format32bppArgb);
                    using (Graphics g = Graphics.FromImage(bmp)) g.DrawImageUnscaled(src, 0, 0);

                    Rectangle rect = new Rectangle(0, 0, w, h);
                    BitmapData data = bmp.LockBits(rect, ImageLockMode.ReadWrite, PixelFormat.Format32bppArgb);
                    try
                    {
                        int count = w * h;
                        int[] px = new int[count];
                        Marshal.Copy(data.Scan0, px, 0, count);

                        bool[] isBg = new bool[count];
                        Queue<int> q = new Queue<int>();
                        for (int x = 0; x < w; x++)
                        {
                            SeedWhite(px, isBg, q, w, h, x, 0);
                            SeedWhite(px, isBg, q, w, h, x, h - 1);
                        }
                        for (int y = 0; y < h; y++)
                        {
                            SeedWhite(px, isBg, q, w, h, 0, y);
                            SeedWhite(px, isBg, q, w, h, w - 1, y);
                        }
                        while (q.Count > 0)
                        {
                            int idx = q.Dequeue();
                            int x = idx % w;
                            int y = idx / w;
                            if (x > 0) SeedWhite(px, isBg, q, w, h, x - 1, y);
                            if (x < w - 1) SeedWhite(px, isBg, q, w, h, x + 1, y);
                            if (y > 0) SeedWhite(px, isBg, q, w, h, x, y - 1);
                            if (y < h - 1) SeedWhite(px, isBg, q, w, h, x, y + 1);
                        }
                        for (int i = 0; i < count; i++)
                        {
                            if (isBg[i]) px[i] = 0;
                        }
                        Marshal.Copy(px, 0, data.Scan0, count);
                    }
                    finally
                    {
                        bmp.UnlockBits(data);
                    }

                    // Pre-scale once with high-quality bicubic so the hero logo is crisp at 1:1.
                    int targetW = (int)Math.Round(targetH * (double)w / h);
                    Bitmap scaled = new Bitmap(targetW, targetH, PixelFormat.Format32bppArgb);
                    using (Graphics sg = Graphics.FromImage(scaled))
                    {
                        sg.InterpolationMode = InterpolationMode.HighQualityBicubic;
                        sg.PixelOffsetMode = PixelOffsetMode.HighQuality;
                        sg.SmoothingMode = SmoothingMode.HighQuality;
                        sg.CompositingQuality = CompositingQuality.HighQuality;
                        sg.Clear(Color.Transparent);
                        sg.DrawImage(bmp, new Rectangle(0, 0, targetW, targetH));
                    }
                    bmp.Dispose();
                    return scaled;
                }
            }
            catch { return null; }
        }

        private static bool IsNearWhite(int argb)
        {
            int r = (argb >> 16) & 0xFF;
            int g = (argb >> 8) & 0xFF;
            int b = argb & 0xFF;
            return r >= 214 && g >= 214 && b >= 214;
        }

        private static void SeedWhite(int[] px, bool[] isBg, Queue<int> q, int w, int h, int x, int y)
        {
            int idx = y * w + x;
            if (isBg[idx]) return;
            if (!IsNearWhite(px[idx])) return;
            isBg[idx] = true;
            q.Enqueue(idx);
        }

        private void SaveSettings()
        {
            try
            {
                List<string> lines = new List<string>();
                lines.Add("# FMA3 launcher settings");
                lines.Add("exe=" + _exePath);
                lines.Add("elf=" + _elfPath);
                lines.Add("pad=" + _padPath);
                lines.Add("disc=" + _discPath);
                lines.Add("window=" + _cboWindow.SelectedIndex.ToString());
                lines.Add("fullscreen=" + (_chkFullscreen.Checked ? "1" : "0"));
                lines.Add("filter=" + _cboFilter.SelectedIndex.ToString());
                lines.Add("aspect=" + _cboAspect.SelectedIndex.ToString());
                lines.Add("texfilter=" + _cboTex.SelectedIndex.ToString());
                lines.Add("upscaler=" + _cboUpscaler.SelectedIndex.ToString());
                lines.Add("aspect_wide=" + (_chkAspectWide.Checked ? "1" : "0"));
                lines.Add("hud=" + (_chkHud.Checked ? "1" : "0"));
                lines.Add("input_map=" + _txtInputMapPath.Text.Trim());
                lines.Add("text_patch_enabled=" + (_chkTextPatch.Checked ? "1" : "0"));
                lines.Add("text_patch=" + _txtTextPatchPath.Text.Trim());
                lines.Add("mods=" + (_chkMods.Checked ? "1" : "0"));
                lines.Add("mod_dir=" + _txtModDir.Text.Trim());
                lines.Add("patch_file=" + _txtPatchFile.Text.Trim());
                lines.Add("patch_verify=" + (_chkPatchVerify.Checked ? "1" : "0"));
                lines.Add("mod_trace=" + (_chkModTrace.Checked ? "1" : "0"));
                lines.Add("iop_rpc_trace=" + (_chkIopRpcTrace.Checked ? "1" : "0"));
                lines.Add("uncapped=" + (_chkUncapped.Checked ? "1" : "0"));
                lines.Add("savestate=" + _txtStatePath.Text.Trim());
                lines.Add("quicksave=" + _txtQuickSavePath.Text.Trim());
                lines.Add("saveattick=" + (_chkSaveAtTick.Checked ? "1" : "0"));
                lines.Add("savetick=" + _txtSaveTick.Text.Trim());
                lines.Add("loadstate=" + (_chkLoadState.Checked ? "1" : "0"));
                lines.Add("minimal=" + (_chkMinimal.Checked ? "1" : "0"));
                lines.Add("force_menu=" + (_chkForceMenu.Checked ? "1" : "0"));
                lines.Add("force_154e10=" + (_chkForce154.Checked ? "1" : "0"));
                lines.Add("disable_confirm_fix=" + (_chkDisableFix.Checked ? "1" : "0"));
                lines.Add("scene_watch=" + (_chkSceneWatch.Checked ? "1" : "0"));
                lines.Add("vu1_trace=" + (_chkVu1Trace.Checked ? "1" : "0"));
                lines.Add("vif1_trace=" + (_chkVif1Trace.Checked ? "1" : "0"));
                lines.Add("show_log=" + (_chkShowLog.Checked ? "1" : "0"));
                File.WriteAllLines(Path.Combine(_launcherDir, "settings.ini"), lines.ToArray());
            }
            catch { }
        }

        // ------------------------------------------------------------- path UI

        private void RefreshPaths()
        {
            _padPath = _txtPadPath.Text.Trim();
            UpdatePathsUi();
        }

        private void UpdatePathsUi()
        {
            SetTile(0, _exePath, false);
            SetTile(1, _elfPath, false);
            SetTile(2, _padPath, false);
            SetTile(3, _discPath, true);

            string[] paths = new string[] { _exePath, _elfPath, _padPath, _discPath };
            string[] fallbacks = new string[] { "(not found)", "(not found)", "(not found)", "(optional \u2014 not set)" };
            for (int i = 0; i < 4; i++)
            {
                string p = paths[i] ?? "";
                bool exists = p.Length > 0 && File.Exists(p);
                _aboutPathVals[i].Text = p.Length == 0 ? fallbacks[i] : (exists ? p : p + "  (missing)");
                _aboutPathVals[i].ForeColor = p.Length == 0 ? Theme.Muted : (exists ? Theme.Text : Theme.Bad);
                _tips.SetToolTip(_aboutPathVals[i], _aboutPathVals[i].Text);
            }
            UpdateBuildStrip();
        }

        private void SetTile(int i, string path, bool optional)
        {
            bool exists = !string.IsNullOrEmpty(path) && File.Exists(path);
            Label state = _tileState[i];
            Label file = _tileFile[i];
            FlatButton btn = _tileBtn[i];
            _tips.SetToolTip(state, path ?? "");
            _tips.SetToolTip(file, path ?? "");
            _tips.SetToolTip(btn, path ?? "");

            if (exists)
            {
                state.Text = "Found \u2713";
                state.ForeColor = Theme.Ok;
                file.Text = Path.GetFileName(path);
                btn.Text = "Change\u2026";
                StyleTileButton(btn, false);
            }
            else if (optional)
            {
                state.Text = "Optional";
                state.ForeColor = Theme.Muted;
                file.Text = "Not set \u2014 not required";
                btn.Text = "Choose file\u2026";
                StyleTileButton(btn, false);
            }
            else
            {
                state.Text = "Missing";
                state.ForeColor = Theme.Bad;
                file.Text = "Click Choose file\u2026 to locate";
                btn.Text = "Choose file\u2026";
                StyleTileButton(btn, true);
            }
        }

        private void StyleTileButton(FlatButton b, bool attention)
        {
            if (attention)
            {
                b.FillColor = Theme.Accent;
                b.HoverColor = Theme.AccentHover;
                b.PressColor = Theme.AccentPress;
                b.BorderColor = Color.Transparent;
                b.ForeColor = Color.FromArgb(0x14, 0x16, 0x1C);
            }
            else
            {
                b.FillColor = Theme.SecondaryFill;
                b.HoverColor = Theme.SecondaryHover;
                b.PressColor = Theme.SecondaryPress;
                b.BorderColor = Theme.InputBorder;
                b.ForeColor = Theme.Text;
            }
            b.Invalidate();
        }

        private void UpdateBuildStrip()
        {
            try
            {
                if (!string.IsNullOrEmpty(_exePath) && File.Exists(_exePath))
                {
                    FileInfo fi = new FileInfo(_exePath);
                    _lblBuildPath.Text = _exePath;
                    _lblBuildPath.ForeColor = Theme.Text;
                    _lblBuildMeta.Text = string.Format("Built {0:yyyy-MM-dd HH:mm}  \u00B7  {1}  \u00B7  {2}",
                        fi.LastWriteTime, FormatSize(fi.Length), Path.GetFileName(_exePath));
                    _lblBuildMeta.ForeColor = Theme.Muted;
                    _tips.SetToolTip(_lblBuildPath, _exePath);
                }
                else
                {
                    _lblBuildPath.Text = "Runner exe not found";
                    _lblBuildPath.ForeColor = Theme.Bad;
                    _lblBuildMeta.Text = "Build the game with tools\\build_game.bat, or choose ps2EntryRunner.exe from the Play tab.";
                    _lblBuildMeta.ForeColor = Theme.Muted;
                    _tips.SetToolTip(_lblBuildPath, _lblBuildMeta.Text);
                }
            }
            catch { }
        }

        private static string FormatSize(long bytes)
        {
            if (bytes >= 1048576) return string.Format("{0:0.00} MB", bytes / 1048576.0);
            if (bytes >= 1024) return string.Format("{0:0.0} KB", bytes / 1024.0);
            return bytes + " B";
        }

        private void BrowseTile(int which)
        {
            if (which == 0) BrowseExe();
            else if (which == 1) BrowseElf();
            else if (which == 2) BrowsePad();
            else if (which == 3) BrowseDisc();
        }

        private void BrowseExe()
        {
            using (OpenFileDialog dlg = new OpenFileDialog())
            {
                dlg.Title = "Select ps2EntryRunner.exe";
                dlg.Filter = "Executable (*.exe)|*.exe|All files (*.*)|*.*";
                dlg.InitialDirectory = SafeDir(_exePath);
                if (!string.IsNullOrEmpty(_exePath)) dlg.FileName = _exePath;
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    _exePath = dlg.FileName;
                    UpdatePathsUi();
                    OnOptionChanged();
                }
            }
        }

        private void BrowseElf()
        {
            using (OpenFileDialog dlg = new OpenFileDialog())
            {
                dlg.Title = "Select PS2 ELF (SLPM_660.73)";
                dlg.Filter = "PS2 ELF (*.73;*.elf)|*.73;*.elf|All files (*.*)|*.*";
                dlg.InitialDirectory = SafeDir(_elfPath);
                if (!string.IsNullOrEmpty(_elfPath)) dlg.FileName = _elfPath;
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    _elfPath = dlg.FileName;
                    UpdatePathsUi();
                    OnOptionChanged();
                }
            }
        }

        private void BrowsePad()
        {
            using (OpenFileDialog dlg = new OpenFileDialog())
            {
                dlg.Title = "Select pad script";
                dlg.Filter = "Pad script (*.txt)|*.txt|All files (*.*)|*.*";
                dlg.InitialDirectory = SafeDir(_padPath);
                if (!string.IsNullOrEmpty(_padPath)) dlg.FileName = _padPath;
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    _padPath = dlg.FileName;
                    _txtPadPath.Text = _padPath;
                    UpdatePathsUi();
                    OnOptionChanged();
                }
            }
        }

        private void BrowseDisc()
        {
            using (OpenFileDialog dlg = new OpenFileDialog())
            {
                dlg.Title = "Select disc image (optional)";
                dlg.Filter = "Disc image (*.iso;*.img;*.bin)|*.iso;*.img;*.bin|All files (*.*)|*.*";
                dlg.InitialDirectory = SafeDir(_discPath.Length > 0 ? _discPath : _repoRoot);
                if (!string.IsNullOrEmpty(_discPath)) dlg.FileName = _discPath;
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    _discPath = dlg.FileName;
                    UpdatePathsUi();
                }
            }
        }

        private void BrowseState()
        {
            using (SaveFileDialog dlg = new SaveFileDialog())
            {
                dlg.Title = "Choose savestate file";
                dlg.Filter = "Savestate (*.bin)|*.bin|All files (*.*)|*.*";
                dlg.DefaultExt = "bin";
                dlg.AddExtension = true;
                dlg.OverwritePrompt = false;
                dlg.InitialDirectory = SafeDir(_txtStatePath.Text);
                string cur = _txtStatePath.Text.Trim();
                if (cur.Length > 0) dlg.FileName = cur;
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    _txtStatePath.Text = dlg.FileName;
                }
            }
        }

        private void BrowseQuickSave()
        {
            using (SaveFileDialog dlg = new SaveFileDialog())
            {
                dlg.Title = "Choose quick save file";
                dlg.Filter = "Savestate (*.bin)|*.bin|All files (*.*)|*.*";
                dlg.DefaultExt = "bin";
                dlg.AddExtension = true;
                dlg.OverwritePrompt = false;
                dlg.InitialDirectory = SafeDir(_txtQuickSavePath.Text.Trim());
                string cur = _txtQuickSavePath.Text.Trim();
                if (cur.Length > 0) dlg.FileName = cur;
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    _txtQuickSavePath.Text = dlg.FileName;
                    OnOptionChanged();
                }
            }
        }

        private static string SafeDir(string filePath)
        {
            try
            {
                if (string.IsNullOrEmpty(filePath)) return "";
                string d = Path.GetDirectoryName(filePath);
                return Directory.Exists(d) ? d : "";
            }
            catch { return ""; }
        }

        private void BrowseInputMap()
        {
            using (OpenFileDialog dlg = new OpenFileDialog())
            {
                dlg.Title = "Select input map (.ini)";
                dlg.Filter = "Input map (*.ini)|*.ini|All files (*.*)|*.*";
                dlg.InitialDirectory = SafeDir(_txtInputMapPath.Text.Trim());
                string cur = _txtInputMapPath.Text.Trim();
                if (cur.Length > 0) dlg.FileName = cur;
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    _inputMapPath = dlg.FileName;
                    _txtInputMapPath.Text = _inputMapPath;
                    OnOptionChanged();
                }
            }
        }

        private void BrowseTextPatch()
        {
            using (FolderBrowserDialog dlg = new FolderBrowserDialog())
            {
                dlg.Description = "Select AGT FMAKamiData folder (contains text_patch.bin)";
                string cur = _txtTextPatchPath.Text.Trim();
                if (cur.Length > 0 && Directory.Exists(cur)) dlg.SelectedPath = cur;
                else if (Directory.Exists(_repoRoot)) dlg.SelectedPath = _repoRoot;
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    _textPatchPath = dlg.SelectedPath;
                    _txtTextPatchPath.Text = _textPatchPath;
                    UpdateModsControls();
                    OnOptionChanged();
                }
            }
        }

        private void BrowseModDir()
        {
            using (FolderBrowserDialog dlg = new FolderBrowserDialog())
            {
                dlg.Description = "Select mod pack folder";
                string cur = _txtModDir.Text.Trim();
                string first = cur.Length > 0 ? cur.Split(';')[0].Trim() : "";
                if (first.Length > 0 && Directory.Exists(first)) dlg.SelectedPath = first;
                else if (Directory.Exists(_repoRoot)) dlg.SelectedPath = _repoRoot;
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    string picked = dlg.SelectedPath;
                    string existing = _txtModDir.Text.Trim();
                    if (existing.Length == 0) _txtModDir.Text = picked;
                    else
                    {
                        bool found = false;
                        foreach (string part in existing.Split(';'))
                        {
                            if (string.Equals(part.Trim(), picked, StringComparison.OrdinalIgnoreCase)) { found = true; break; }
                        }
                        if (!found) _txtModDir.Text = existing + ";" + picked;
                    }
                    _modDirPath = _txtModDir.Text.Trim();
                    OnOptionChanged();
                }
            }
        }

        private void BrowsePatchFile()
        {
            using (OpenFileDialog dlg = new OpenFileDialog())
            {
                dlg.Title = "Select pnach patch file";
                dlg.Filter = "PNACH patch (*.pnach)|*.pnach|All files (*.*)|*.*";
                dlg.InitialDirectory = SafeDir(_txtPatchFile.Text.Trim());
                string cur = _txtPatchFile.Text.Trim();
                if (cur.Length > 0) dlg.FileName = cur;
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    _patchFilePath = dlg.FileName;
                    _txtPatchFile.Text = _patchFilePath;
                    OnOptionChanged();
                }
            }
        }

        private void UpdateModsControls()
        {
            string tp = _txtTextPatchPath != null ? _txtTextPatchPath.Text.Trim() : "";
            bool hasDir = tp.Length > 0 && Directory.Exists(tp);
            if (_chkTextPatch != null)
            {
                _chkTextPatch.Enabled = hasDir;
                if (!hasDir && _chkTextPatch.Checked) _chkTextPatch.Checked = false;
                _chkTextPatch.Invalidate();
            }
        }

        private void OnTickKeyPress(object sender, KeyPressEventArgs e)
        {
            if (!char.IsControl(e.KeyChar) && !char.IsDigit(e.KeyChar)) e.Handled = true;
        }

        private void UpdateForcedControls()
        {
            bool minimal = _chkMinimal.Checked;
            _chkForceMenu.Enabled = !minimal;
            _chkForce154.Enabled = !minimal;
            _chkDisableFix.Enabled = !minimal;
            _chkForceMenu.Invalidate();
            _chkForce154.Invalidate();
            _chkDisableFix.Invalidate();
        }

        private void UpdateSavestateControls()
        {
            bool save = _chkSaveAtTick.Checked;
            _txtSaveTick.Enabled = save;
            _txtStatePath.Enabled = save || _chkLoadState.Checked;
        }

        private void UpdateLogVisibility()
        {
            bool show = _chkShowLog.Checked;
            _txtLog.Visible = show;
            _lblLogHint.Visible = !show;
        }

        private void UpdateEnvPreview()
        {
            if (!_uiReady || _txtEnvPreview == null) return;
            string err;
            Dictionary<string, string> env = BuildEnvironment(false, out err);
            StringBuilder sb = new StringBuilder();
            List<string> keys = new List<string>(env.Keys);
            keys.Sort(StringComparer.OrdinalIgnoreCase);
            foreach (string k in keys) sb.AppendLine(k + "=" + env[k]);
            if (keys.Count == 0) sb.AppendLine("(no PS2X_* variables)");
            sb.AppendLine();
            sb.AppendLine("# " + DescribeSelectionSummary());
            _txtEnvPreview.Text = sb.ToString();
        }

        private string DescribeSelectionSummary()
        {
            return "Preview only \u2014 values passed on next Play.";
        }

        private void OpenFolder(string dir)
        {
            try
            {
                if (string.IsNullOrEmpty(dir)) return;
                if (!Directory.Exists(dir)) Directory.CreateDirectory(dir);
                Process.Start("explorer.exe", "\"" + dir + "\"");
            }
            catch (Exception ex)
            {
                MessageBox.Show(this, "Could not open folder:\r\n" + ex.Message, AppTitle, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
        }

        private void SaveLogAs()
        {
            if (_logLines.Count == 0)
            {
                MessageBox.Show(this, "The log tail is empty \u2014 nothing to save yet.", AppTitle, MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            using (SaveFileDialog dlg = new SaveFileDialog())
            {
                dlg.Title = "Save log tail";
                dlg.Filter = "Log file (*.log;*.txt)|*.log;*.txt|All files (*.*)|*.*";
                dlg.DefaultExt = "log";
                dlg.InitialDirectory = _logsDir;
                dlg.FileName = "run_tail_" + DateTime.Now.ToString("yyyyMMdd_HHmmss") + ".log";
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    try
                    {
                        File.WriteAllLines(dlg.FileName, _logLines.ToArray(), new UTF8Encoding(false));
                    }
                    catch (Exception ex)
                    {
                        MessageBox.Show(this, "Could not save log:\r\n" + ex.Message, AppTitle, MessageBoxButtons.OK, MessageBoxIcon.Error);
                    }
                }
            }
        }

        // ------------------------------------------------------------- launch/stop

        private Dictionary<string, string> BuildEnvironment(bool strict, out string error)
        {
            error = null;
            Dictionary<string, string> env = new Dictionary<string, string>();

            // Core minimal 3D recipe.
            env["PS2X_IRQ_THREAD_STACK"] = "1";
            env["PS2X_SIF_IOP_STANDIN"] = "1";
            if (_chkUncapped.Checked) env["PS2X_UNCAPPED_FPS"] = "1";
            if (!string.IsNullOrEmpty(_padPath)) env["PS2X_PAD_SCRIPT_FILE"] = _padPath;
            string inputMap = _txtInputMapPath.Text.Trim();
            if (inputMap.Length > 0) env["PS2X_INPUT_MAP"] = inputMap;

            // Display (runtime-optional; passed when selected).
            if (_cboWindow.SelectedIndex == 1) env["PS2X_WINDOW"] = "1280x896";
            else if (_cboWindow.SelectedIndex == 2) env["PS2X_WINDOW"] = "1920x1080";
            if (_chkFullscreen.Checked) env["PS2X_FULLSCREEN"] = "1";
            if (_cboFilter.SelectedIndex == 1) env["PS2X_FILTER"] = "linear";
            else if (_cboFilter.SelectedIndex == 2) env["PS2X_FILTER"] = "nearest";
            if (_cboAspect.SelectedIndex == 1) env["PS2X_ASPECT"] = "16:9";
            if (_cboTex.SelectedIndex == 1) env["PS2X_TEX_FILTER"] = "linear";
            else if (_cboTex.SelectedIndex == 2) env["PS2X_TEX_FILTER"] = "nearest";
            string[] upscalers = new string[] { "", "nearest", "linear", "fsr", "easu", "integer" };
            int upIdx = _cboUpscaler.SelectedIndex;
            if (upIdx > 0 && upIdx < upscalers.Length) env["PS2X_UPSCALER"] = upscalers[upIdx];
            if (_chkAspectWide.Checked) env["PS2X_ASPECT_WIDE"] = "1";
            if (_chkHud.Checked) env["PS2X_HUD"] = "1";

            // Mods & patches (env-gated, off by default).
            if (_chkTextPatch.Checked)
            {
                string tp = _txtTextPatchPath.Text.Trim();
                if (tp.Length == 0)
                {
                    if (strict)
                    {
                        error = "English translation is checked but no AGT data folder is set.";
                        return null;
                    }
                }
                else if (strict && !Directory.Exists(tp))
                {
                    error = "English translation folder not found:\r\n" + tp;
                    return null;
                }
                else
                {
                    env["PS2X_TEXT_PATCH"] = tp;
                }
            }
            if (_chkMods.Checked) env["PS2X_MODS"] = "1";
            string modDir = _txtModDir.Text.Trim();
            if (modDir.Length > 0)
            {
                if (strict)
                {
                    foreach (string part in modDir.Split(';'))
                    {
                        string p = part.Trim();
                        if (p.Length == 0) continue;
                        if (!Directory.Exists(p))
                        {
                            error = "Mod pack folder not found:\r\n" + p;
                            return null;
                        }
                    }
                }
                env["PS2X_MOD_DIR"] = modDir;
            }
            string patchFile = _txtPatchFile.Text.Trim();
            if (patchFile.Length > 0)
            {
                if (strict && !File.Exists(patchFile))
                {
                    error = "Patch file not found:\r\n" + patchFile;
                    return null;
                }
                env["PS2X_PATCH_FILE"] = patchFile;
            }
            if (_chkPatchVerify.Checked) env["PS2X_PATCH_VERIFY"] = "1";
            if (_chkModTrace.Checked) env["PS2X_MOD_TRACE"] = "1";
            if (_chkIopRpcTrace.Checked) env["PS2X_IOP_RPC_TRACE"] = "1";

            // Forced recipe flags.
            bool minimal = _chkMinimal.Checked;
            if (minimal || _chkForceMenu.Checked) env["PS2X_FORCE_MENU_CONFIRM"] = "1";
            if (minimal || _chkForce154.Checked) env["PS2X_FORCE_154E10_BIT8"] = "1";
            if (minimal || _chkDisableFix.Checked) env["PS2X_DISABLE_CONFIRM_PATH_FIX"] = "1";

            // Diagnostics.
            if (_chkSceneWatch.Checked) env["PS2X_SCENE_WATCH"] = "1";
            if (_chkVu1Trace.Checked) env["PS2X_VU1_TRACE"] = "1";
            if (_chkVif1Trace.Checked) env["PS2X_VIF1_TRACE"] = "1";

            // Savestate.
            string statePath = _txtStatePath.Text.Trim();
            string quickSavePath = _txtQuickSavePath.Text.Trim();
            if (quickSavePath.Length > 0) env["PS2X_QUICKSAVE_PATH"] = quickSavePath;
            if (_chkSaveAtTick.Checked)
            {
                long tick;
                if (!long.TryParse(_txtSaveTick.Text.Trim(), out tick) || tick <= 0)
                {
                    if (strict)
                    {
                        error = "Save tick must be a positive integer (EE VSync tick, e.g. 200000).";
                        return null;
                    }
                }
                else
                {
                    string sp = statePath;
                    if (sp.Length == 0) sp = Path.Combine(_launcherDir, string.Format("savestate_{0}.bin", tick));
                    if (strict)
                    {
                        try
                        {
                            string dir = Path.GetDirectoryName(sp);
                            if (!string.IsNullOrEmpty(dir) && !Directory.Exists(dir)) Directory.CreateDirectory(dir);
                        }
                        catch (Exception ex)
                        {
                            error = "Cannot create savestate folder: " + ex.Message;
                            return null;
                        }
                    }
                    env["PS2X_SAVE_STATE_AT_TICK"] = tick.ToString();
                    env["PS2X_SAVE_STATE_PATH"] = sp;
                    env["PS2X_SAVE_STATE_EXIT"] = "1";
                }
            }
            if (_chkLoadState.Checked)
            {
                if (statePath.Length == 0)
                {
                    if (strict)
                    {
                        error = "Load savestate is checked but no savestate .bin path was chosen.";
                        return null;
                    }
                }
                else if (strict && !File.Exists(statePath))
                {
                    error = "Savestate file not found:\r\n" + statePath;
                    return null;
                }
                else
                {
                    env["PS2X_LOAD_STATE"] = statePath;
                }
            }
            return env;
        }

        private void LaunchGame()
        {
            if (_running) return;

            if (string.IsNullOrEmpty(_exePath) || !File.Exists(_exePath))
            {
                MessageBox.Show(this,
                    "Runner executable not found:\r\n" + (_exePath ?? "(not set)") +
                    "\r\n\r\nBuild the recompiled game first (tools\\build_game.bat) or use Choose file\u2026 on the Runner exe tile.",
                    AppTitle, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            if (string.IsNullOrEmpty(_elfPath) || !File.Exists(_elfPath))
            {
                MessageBox.Show(this,
                    "Game ELF not found:\r\n" + (_elfPath ?? "(not set)") +
                    "\r\n\r\nExtract SLPM_660.73 into the game folder or use Choose file\u2026 on the Game ELF tile.",
                    AppTitle, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            if (string.IsNullOrEmpty(_padPath) || !File.Exists(_padPath))
            {
                MessageBox.Show(this,
                    "Pad script not found:\r\n" + (_padPath ?? "(not set)") +
                    "\r\n\r\nThe minimal working recipe needs pad_script_extended3.txt. Use Choose file\u2026 on the Pad script tile or the Input tab.",
                    AppTitle, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            string gameDir = Path.GetDirectoryName(_elfPath);
            if (string.IsNullOrEmpty(gameDir) || !Directory.Exists(gameDir))
            {
                MessageBox.Show(this, "Game folder not found:\r\n" + gameDir, AppTitle, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            string error;
            Dictionary<string, string> env = BuildEnvironment(true, out error);
            if (env == null)
            {
                MessageBox.Show(this, error, AppTitle, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            string timestamp = DateTime.Now.ToString("yyyyMMdd_HHmmss");

            ProcessStartInfo psi = new ProcessStartInfo();
            psi.FileName = _exePath;
            psi.Arguments = "\"" + Path.GetFileName(_elfPath) + "\"";
            psi.WorkingDirectory = gameDir;
            psi.UseShellExecute = false;
            psi.CreateNoWindow = true;
            psi.RedirectStandardOutput = true;
            psi.RedirectStandardError = true;

            // Deterministic child environment: drop inherited PS2X_* keys first.
            try
            {
                List<string> stale = new List<string>();
                foreach (string k in psi.EnvironmentVariables.Keys) stale.Add(k);
                foreach (string k in stale)
                {
                    if (k.StartsWith("PS2X_", StringComparison.OrdinalIgnoreCase)) psi.EnvironmentVariables.Remove(k);
                }
                foreach (KeyValuePair<string, string> kv in env) psi.EnvironmentVariables[kv.Key] = kv.Value;
            }
            catch (Exception ex)
            {
                MessageBox.Show(this, "Failed to build environment: " + ex.Message, AppTitle, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }

            // Reset log state.
            lock (_logLock) { _pending.Clear(); _dropped = 0; }
            _logLines.Clear();
            _txtLog.Clear();
            CloseWriters();

            try
            {
                string logsDir = Path.Combine(_launcherDir, "logs");
                Directory.CreateDirectory(logsDir);
                _logsDir = logsDir;
                string outPath = Path.Combine(logsDir, "run_" + timestamp + ".out");
                string errPath = Path.Combine(logsDir, "run_" + timestamp + ".err");
                UTF8Encoding utf8 = new UTF8Encoding(false);
                _outWriter = new StreamWriter(outPath, false, utf8);
                _outWriter.AutoFlush = true;
                _errWriter = new StreamWriter(errPath, false, utf8);
                _errWriter.AutoFlush = true;
                _writersOpen = true;

                StringBuilder hdr = new StringBuilder();
                hdr.AppendLine("=== FMA3 Launcher run " + DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + " ===");
                hdr.AppendLine("exe: " + _exePath);
                hdr.AppendLine("args: " + psi.Arguments);
                hdr.AppendLine("cwd: " + gameDir);
                List<string> keys = new List<string>(env.Keys);
                keys.Sort(StringComparer.OrdinalIgnoreCase);
                foreach (string k in keys) hdr.AppendLine("env " + k + "=" + env[k]);
                hdr.AppendLine("--- stdout ---");
                _outWriter.Write(hdr.ToString());
                _logLines.Add("Launching " + Path.GetFileName(_exePath) + " " + psi.Arguments + "  (cwd: " + gameDir + ")");
                foreach (string k in keys) _logLines.Add("  " + k + "=" + env[k]);
                _logLines.Add("--- runner output ---");
                UpdateLogView();
            }
            catch (Exception ex)
            {
                CloseWriters();
                MessageBox.Show(this, "Failed to create log files:\r\n" + ex.Message, AppTitle, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }

            try
            {
                Process p = new Process();
                p.StartInfo = psi;
                p.OutputDataReceived += OnOutputData;
                p.ErrorDataReceived += OnErrorData;
                p.EnableRaisingEvents = true;
                p.Exited += OnProcessExited;
                p.Start();
                p.BeginOutputReadLine();
                p.BeginErrorReadLine();

                _proc = p;
                _running = true;
                _sw.Reset();
                _sw.Start();

                _btnPlay.Enabled = false;
                _btnStop.Enabled = true;
                ShowTab(0);
                SetStatus("\u25CF  Running \u00B7 00:00:00", Theme.Accent);
                _lblLastRun.ForeColor = Theme.Accent;
                _lblLastRun.Text = "Running\u2026 started " + DateTime.Now.ToString("HH:mm:ss");
            }
            catch (Exception ex)
            {
                CloseWriters();
                _running = false;
                _proc = null;
                _btnPlay.Enabled = true;
                _btnStop.Enabled = false;
                SetStatus("\u25CF  Launch failed", Theme.Bad);
                MessageBox.Show(this, "Could not start the runner:\r\n\r\n" + ex.Message, AppTitle, MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        private void StopGame()
        {
            Process p = _proc;
            if (p == null || !_running) return;
            try
            {
                if (!p.HasExited)
                {
                    SetStatus("\u25CF  Stopping\u2026", Theme.Accent);
                    ProcessStartInfo ksi = new ProcessStartInfo();
                    ksi.FileName = "taskkill";
                    ksi.Arguments = string.Format("/PID {0} /T /F", p.Id);
                    ksi.UseShellExecute = false;
                    ksi.CreateNoWindow = true;
                    ksi.WindowStyle = ProcessWindowStyle.Hidden;
                    using (Process tk = Process.Start(ksi))
                    {
                        if (tk != null) tk.WaitForExit(3000);
                    }
                    if (!p.HasExited)
                    {
                        try { p.Kill(); } catch { }
                    }
                }
            }
            catch
            {
                try { if (!p.HasExited) p.Kill(); } catch { }
            }
        }

        private void OnOutputData(object sender, DataReceivedEventArgs e)
        {
            if (e.Data == null) return;
            AppendIncoming(e.Data, false);
        }

        private void OnErrorData(object sender, DataReceivedEventArgs e)
        {
            if (e.Data == null) return;
            AppendIncoming(e.Data, true);
        }

        private void AppendIncoming(string line, bool isErr)
        {
            lock (_logLock)
            {
                if (_pending.Count >= MaxPending)
                {
                    _pending.Dequeue();
                    _dropped++;
                }
                LogEntry le;
                le.Line = line;
                le.IsErr = isErr;
                _pending.Enqueue(le);
            }
        }

        private void OnProcessExited(object sender, EventArgs e)
        {
            try
            {
                if (IsDisposed || !IsHandleCreated) return;
                BeginInvoke(new MethodInvoker(delegate { HandleProcessExited(); }));
            }
            catch { }
        }

        private void HandleProcessExited()
        {
            if (!_running) return;
            _running = false;
            _sw.Stop();
            int code = -1;
            Process p = _proc;
            _proc = null;
            if (p != null)
            {
                try { code = p.ExitCode; } catch { }
                try { p.Dispose(); } catch { }
            }
            _btnPlay.Enabled = true;
            _btnStop.Enabled = false;
            string elapsed = FormatElapsed(_sw.Elapsed);
            SetStatus(string.Format("\u25CF  Exited (code {0}) \u00B7 {1}", code, elapsed),
                code == 0 ? Theme.Ok : Theme.Bad);
            _lblLastRun.ForeColor = code == 0 ? Theme.Ok : Theme.Bad;
            _lblLastRun.Text = string.Format("{0} \u00B7 {1} \u00B7 {2}", code == 0 ? "Exited code 0" : "Exit code " + code, elapsed, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"));
            AppendIncoming(string.Format("--- process exited with code {0} after {1} ---", code, elapsed), false);
        }

        private void OnTimerTick(object sender, EventArgs e)
        {
            if (_running && _sw.IsRunning)
            {
                SetStatus("\u25CF  Running \u00B7 " + FormatElapsed(_sw.Elapsed), Theme.Accent);
            }
            DrainPending();
        }

        private void DrainPending()
        {
            List<LogEntry> batch = new List<LogEntry>();
            int droppedNow = 0;
            lock (_logLock)
            {
                while (_pending.Count > 0 && batch.Count < 500)
                {
                    batch.Add(_pending.Dequeue());
                }
                droppedNow = _dropped;
                _dropped = 0;
            }
            if (batch.Count == 0 && droppedNow == 0)
            {
                if (!_running && _writersOpen) CloseWriters();
                return;
            }

            StringBuilder outSb = new StringBuilder();
            StringBuilder errSb = new StringBuilder();
            if (droppedNow > 0)
            {
                string note = string.Format("... ({0} lines dropped from tail) ...", droppedNow);
                _logLines.Add(note);
                outSb.AppendLine(note);
            }
            foreach (LogEntry le in batch)
            {
                _logLines.Add(le.IsErr ? "[err] " + le.Line : le.Line);
                if (le.IsErr) errSb.AppendLine(le.Line);
                else outSb.AppendLine(le.Line);
            }
            while (_logLines.Count > MaxLogLines) _logLines.RemoveAt(0);

            if (_writersOpen)
            {
                try
                {
                    if (outSb.Length > 0 && _outWriter != null) _outWriter.Write(outSb.ToString());
                    if (errSb.Length > 0 && _errWriter != null) _errWriter.Write(errSb.ToString());
                }
                catch { }
            }
            UpdateLogView();
        }

        private void UpdateLogView()
        {
            if (!_chkShowLog.Checked) return;
            string text = string.Join("\r\n", _logLines.ToArray());
            if (_txtLog.Text != text)
            {
                _txtLog.Text = text;
                _txtLog.SelectionStart = _txtLog.TextLength;
                _txtLog.ScrollToCaret();
            }
        }

        private void CloseWriters()
        {
            try { if (_outWriter != null) _outWriter.Dispose(); } catch { }
            try { if (_errWriter != null) _errWriter.Dispose(); } catch { }
            _outWriter = null;
            _errWriter = null;
            _writersOpen = false;
        }

        private void SetStatus(string text, Color color)
        {
            _lblStatus.Text = text;
            _lblStatus.ForeColor = color;
        }

        private static string FormatElapsed(TimeSpan t)
        {
            return string.Format("{0}:{1:00}:{2:00}", (int)t.TotalHours, t.Minutes, t.Seconds);
        }

        private void OnFormClosing(object sender, FormClosingEventArgs e)
        {
            try
            {
                if (_running) StopGame();
                SaveSettings();
            }
            catch { }
            try { CloseWriters(); } catch { }
        }
    }

    internal static class Program
    {
        [DllImport("user32.dll")]
        private static extern bool SetProcessDPIAware();

        [DllImport("user32.dll")]
        private static extern bool PrintWindow(IntPtr hwnd, IntPtr hdc, uint flags);

        [STAThread]
        private static void Main(string[] args)
        {
            try { SetProcessDPIAware(); } catch { }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            string shotPath = null;
            int shotTab = 0;
            for (int i = 0; args != null && i < args.Length; i++)
            {
                if (args[i] == "--screenshot" && i + 1 < args.Length) shotPath = args[++i];
                else if (args[i] == "--tab" && i + 1 < args.Length)
                {
                    int t;
                    if (int.TryParse(args[++i], out t)) shotTab = t;
                }
            }
            if (!string.IsNullOrEmpty(shotPath))
            {
                RunScreenshot(shotPath, shotTab);
                return;
            }
            Application.Run(new MainForm());
        }

        private static void RunScreenshot(string path, int tab)
        {
            using (MainForm form = new MainForm())
            {
                form.StartPosition = FormStartPosition.Manual;
                form.Location = new Point(-4000, -4000);
                form.Show();
                form.SelectTab(tab);
                for (int i = 0; i < 8; i++) { Application.DoEvents(); System.Threading.Thread.Sleep(40); }
                form.Refresh();
                Application.DoEvents();
                using (Bitmap bmp = new Bitmap(form.Width, form.Height))
                {
                    bool ok = false;
                    try
                    {
                        using (Graphics g = Graphics.FromImage(bmp))
                        {
                            IntPtr hdc = g.GetHdc();
                            try { ok = PrintWindow(form.Handle, hdc, 2); }
                            finally { g.ReleaseHdc(hdc); }
                        }
                    }
                    catch { ok = false; }
                    if (!ok)
                    {
                        form.DrawToBitmap(bmp, new Rectangle(0, 0, form.Width, form.Height));
                    }
                    bmp.Save(path, ImageFormat.Png);
                }
                form.Close();
            }
        }
    }
}
