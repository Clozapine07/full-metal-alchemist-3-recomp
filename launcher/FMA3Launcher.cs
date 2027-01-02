// language: C#, file: launcher/FMA3Launcher.cs, target: Windows 10/11, .NET Framework 4.x (csc 4.0.30319, C# 5)
// Fullmetal Alchemist 3 — Recomp Launcher: single-file WinForms front end for ps2EntryRunner.exe.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace Fma3Launcher
{
    internal static class Theme
    {
        public static readonly Color Bg = Color.FromArgb(0x14, 0x16, 0x1C);
        public static readonly Color HeaderBg = Color.FromArgb(0x1A, 0x1D, 0x26);
        public static readonly Color Card = Color.FromArgb(0x1A, 0x1E, 0x27);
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
        public static readonly Color ChipBg = Color.FromArgb(0x22, 0x27, 0x35);
        public static readonly Color ChipHover = Color.FromArgb(0x2C, 0x32, 0x43);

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
                            new PointF(gx, cy - 6.5f),
                            new PointF(gx, cy + 6.5f),
                            new PointF(gx + 11f, cy)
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
                    using (SolidBrush b = new SolidBrush(Enabled ? (_hover ? Theme.AccentHover : Theme.Accent) : Theme.DisabledText))
                        g.FillPath(b, path);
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
                    using (SolidBrush b = new SolidBrush(Enabled ? (_hover ? Color.FromArgb(0x2E, 0x35, 0x47) : Theme.InputBg) : Theme.DisabledFill))
                        g.FillPath(b, path);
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
        private string _logsDir;

        private PictureBox _logo;
        private FlatButton _chipExe;
        private FlatButton _chipElf;
        private FlatButton _chipPad;

        private FlatButton _btnLaunch;
        private FlatButton _btnStop;
        private Label _lblStatus;

        private DarkCombo _cboWindow;
        private FlatCheck _chkFullscreen;
        private DarkCombo _cboFilter;
        private DarkCombo _cboAspect;
        private DarkCombo _cboTex;
        private TextBox _txtPadPath;
        private FlatCheck _chkUncapped;
        private TextBox _txtStatePath;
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
        private FlatCheck _chkShowLog;
        private TextBox _txtLog;
        private Label _lblLogHint;
        private ToolTip _tips;
        private System.Windows.Forms.Timer _timer;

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
            _tips.InitialDelay = 350;
            _tips.ReshowDelay = 100;

            BuildUi();
            DetectAndLoad();
            RefreshPaths();
            UpdateSavestateControls();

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
                // .NET Framework 4.x reports 6.x without an app manifest, so probe by build/HRESULT instead of gating on Major.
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
            ClientSize = new Size(900, 620);
            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = false;
            MinimizeBox = true;
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Theme.Bg;
            ForeColor = Theme.Text;
            AutoScaleMode = AutoScaleMode.None;
            DoubleBuffered = true;
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

            // ---- header
            Panel header = new Panel();
            header.Location = new Point(0, 0);
            header.Size = new Size(900, 104);
            header.BackColor = Theme.HeaderBg;
            header.Paint += delegate(object s, PaintEventArgs e)
            {
                using (SolidBrush b = new SolidBrush(Theme.Accent))
                    e.Graphics.FillRectangle(b, 0, header.Height - 2, header.Width, 2);
            };
            Controls.Add(header);

            _logo = new PictureBox();
            _logo.Location = new Point(16, 4);
            _logo.Size = new Size(176, 96);
            _logo.SizeMode = PictureBoxSizeMode.CenterImage;
            _logo.BackColor = Theme.HeaderBg;
            header.Controls.Add(_logo);

            Label lblTitle = new Label();
            lblTitle.AutoSize = true;
            lblTitle.Text = "FULLMETAL ALCHEMIST 3";
            lblTitle.Font = new Font("Segoe UI", 17f, FontStyle.Bold);
            lblTitle.ForeColor = Theme.Text;
            lblTitle.BackColor = Theme.HeaderBg;
            lblTitle.Location = new Point(210, 14);
            header.Controls.Add(lblTitle);

            Label lblSub = new Label();
            lblSub.AutoSize = true;
            lblSub.Text = "RECOMP LAUNCHER  \u00B7  SLPM_660.73  \u00B7  PS2X RUNTIME";
            lblSub.Font = new Font("Segoe UI", 8.5f, FontStyle.Bold);
            lblSub.ForeColor = Theme.Accent;
            lblSub.BackColor = Theme.HeaderBg;
            lblSub.Location = new Point(212, 46);
            header.Controls.Add(lblSub);

            _chipExe = MakeChip(212, 70, 180);
            _chipExe.Click += delegate { BrowseExe(); };
            header.Controls.Add(_chipExe);

            _chipElf = MakeChip(398, 70, 148);
            _chipElf.Click += delegate { BrowseElf(); };
            header.Controls.Add(_chipElf);

            _chipPad = MakeChip(552, 70, 172);
            _chipPad.Click += delegate { BrowsePad(); };
            header.Controls.Add(_chipPad);

            Label lblChipHint = new Label();
            lblChipHint.AutoSize = true;
            lblChipHint.Text = "click a status chip to change its path";
            lblChipHint.Font = new Font("Segoe UI", 7.5f);
            lblChipHint.ForeColor = Theme.Muted;
            lblChipHint.BackColor = Theme.HeaderBg;
            lblChipHint.Location = new Point(734, 75);
            header.Controls.Add(lblChipHint);

            // ---- Play card
            CardPanel cardPlay = MakeCard(12, 112, 440, 132, "PLAY");
            Controls.Add(cardPlay);

            _btnLaunch = new FlatButton();
            _btnLaunch.Location = new Point(14, 34);
            _btnLaunch.Size = new Size(412, 50);
            _btnLaunch.Text = "Launch Game";
            _btnLaunch.Font = new Font("Segoe UI", 13.5f, FontStyle.Bold);
            _btnLaunch.ForeColor = Color.FromArgb(0x14, 0x16, 0x1C);
            _btnLaunch.FillColor = Theme.Accent;
            _btnLaunch.HoverColor = Theme.AccentHover;
            _btnLaunch.PressColor = Theme.AccentPress;
            _btnLaunch.BorderColor = Color.Transparent;
            _btnLaunch.CornerRadius = 8;
            _btnLaunch.Glyph = 1;
            _btnLaunch.Click += delegate { LaunchGame(); };
            cardPlay.Controls.Add(_btnLaunch);

            _btnStop = new FlatButton();
            _btnStop.Location = new Point(14, 92);
            _btnStop.Size = new Size(116, 30);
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
            _lblStatus.Location = new Point(142, 92);
            _lblStatus.Size = new Size(284, 30);
            _lblStatus.TextAlign = ContentAlignment.MiddleLeft;
            _lblStatus.Font = new Font("Segoe UI", 9f, FontStyle.Bold);
            _lblStatus.ForeColor = Theme.Text;
            _lblStatus.BackColor = Theme.Card;
            _lblStatus.AutoEllipsis = true;
            _lblStatus.Text = "\u25CF  Ready";
            cardPlay.Controls.Add(_lblStatus);

            // ---- Savestate card
            CardPanel cardState = MakeCard(12, 252, 440, 208, "SAVESTATE");
            Controls.Add(cardState);

            cardState.Controls.Add(MakeFieldLabel("Save file", 16, 37, 70));
            _txtStatePath = MakeTextBox(88, 34, 256, 24);
            _tips.SetToolTip(_txtStatePath, "Savestate .bin path. Used for saving at a tick and/or loading on launch.");
            cardState.Controls.Add(_txtStatePath);
            FlatButton btnState = MakeSecondaryButton("Browse\u2026", 350, 33, 74, 26);
            btnState.Click += delegate { BrowseState(); };
            cardState.Controls.Add(btnState);

            _chkSaveAtTick = MakeCheck("Save at tick", 16, 70, 108, 22);
            _chkSaveAtTick.CheckedChanged += delegate { UpdateSavestateControls(); };
            cardState.Controls.Add(_chkSaveAtTick);

            _txtSaveTick = MakeTextBox(126, 70, 104, 24);
            _txtSaveTick.Text = "200000";
            _txtSaveTick.TextAlign = HorizontalAlignment.Center;
            _txtSaveTick.KeyPress += OnTickKeyPress;
            cardState.Controls.Add(_txtSaveTick);

            Label lblTickHint = new Label();
            lblTickHint.AutoSize = true;
            lblTickHint.Text = "EE VSync tick (e.g. 200000)";
            lblTickHint.Font = new Font("Segoe UI", 8f);
            lblTickHint.ForeColor = Theme.Muted;
            lblTickHint.BackColor = Theme.Card;
            lblTickHint.Location = new Point(238, 74);
            cardState.Controls.Add(lblTickHint);

            _chkLoadState = MakeCheck("Load savestate on launch", 16, 102, 300, 22);
            cardState.Controls.Add(_chkLoadState);

            Label lblStateHint = new Label();
            lblStateHint.AutoSize = false;
            lblStateHint.Location = new Point(16, 136);
            lblStateHint.Size = new Size(408, 56);
            lblStateHint.Text = "Save at tick sets PS2X_SAVE_STATE_AT_TICK + PS2X_SAVE_STATE_PATH and exits the run when the tick is reached (PS2X_SAVE_STATE_EXIT=1). Load restores the .bin via PS2X_LOAD_STATE.";
            lblStateHint.Font = new Font("Segoe UI", 7.75f);
            lblStateHint.ForeColor = Theme.Muted;
            lblStateHint.BackColor = Theme.Card;
            cardState.Controls.Add(lblStateHint);

            // ---- Display card
            CardPanel cardDisplay = MakeCard(460, 112, 428, 124, "DISPLAY");
            Controls.Add(cardDisplay);

            cardDisplay.Controls.Add(MakeFieldLabel("Window size", 16, 37, 80));
            _cboWindow = MakeCombo(96, 34, 140);
            _cboWindow.Items.AddRange(new object[] { "Default (640x448)", "1280x896", "1920x1080" });
            _cboWindow.SelectedIndex = 0;
            cardDisplay.Controls.Add(_cboWindow);
            _tips.SetToolTip(_cboWindow, "PS2X_WINDOW \u2014 requested window/render size. Default keeps 640x448. Runtime-optional: ignored by builds that do not read it.");

            _chkFullscreen = MakeCheck("Fullscreen", 252, 36, 110, 22);
            cardDisplay.Controls.Add(_chkFullscreen);
            _tips.SetToolTip(_chkFullscreen, "PS2X_FULLSCREEN=1 \u2014 borderless fullscreen. Runtime-optional.");

            cardDisplay.Controls.Add(MakeFieldLabel("Present", 16, 65, 80));
            _cboFilter = MakeCombo(96, 62, 140);
            _cboFilter.Items.AddRange(new object[] { "Default", "Linear", "Nearest" });
            _cboFilter.SelectedIndex = 0;
            cardDisplay.Controls.Add(_cboFilter);
            _tips.SetToolTip(_cboFilter, "PS2X_FILTER=linear|nearest \u2014 output present filter. Runtime-optional.");

            cardDisplay.Controls.Add(MakeFieldLabel("Aspect", 252, 65, 50));
            _cboAspect = MakeCombo(304, 62, 108);
            _cboAspect.Items.AddRange(new object[] { "4:3 native", "16:9 stretched" });
            _cboAspect.SelectedIndex = 0;
            cardDisplay.Controls.Add(_cboAspect);
            _tips.SetToolTip(_cboAspect, "PS2X_ASPECT=16:9 \u2014 16:9 stretches the 4:3 frame; default is native 4:3. Runtime-optional.");

            cardDisplay.Controls.Add(MakeFieldLabel("Texture filter", 16, 93, 80));
            _cboTex = MakeCombo(96, 90, 140);
            _cboTex.Items.AddRange(new object[] { "Default", "Linear", "Nearest" });
            _cboTex.SelectedIndex = 0;
            cardDisplay.Controls.Add(_cboTex);
            _tips.SetToolTip(_cboTex, "PS2X_TEX_FILTER=linear|nearest \u2014 texture sampling filter. Runtime-optional.");

            // ---- Input card
            CardPanel cardInput = MakeCard(460, 244, 428, 94, "INPUT");
            Controls.Add(cardInput);

            cardInput.Controls.Add(MakeFieldLabel("Pad script", 16, 36, 70));
            _txtPadPath = MakeTextBox(88, 34, 256, 24);
            _txtPadPath.TextChanged += delegate { _padPath = _txtPadPath.Text.Trim(); UpdateChips(); };
            _tips.SetToolTip(_txtPadPath, "PS2X_PAD_SCRIPT_FILE \u2014 full path to the pad script (default: pad_script_extended3.txt in the repo root).");
            cardInput.Controls.Add(_txtPadPath);
            FlatButton btnPad = MakeSecondaryButton("Browse\u2026", 350, 33, 74, 26);
            btnPad.Click += delegate { BrowsePad(); };
            cardInput.Controls.Add(btnPad);

            _chkUncapped = MakeCheck("Uncapped FPS", 16, 64, 200, 22);
            _chkUncapped.Checked = true;
            cardInput.Controls.Add(_chkUncapped);
            _tips.SetToolTip(_chkUncapped, "PS2X_UNCAPPED_FPS=1 \u2014 run as fast as possible instead of the 60 Hz cap. Part of the minimal 3D recipe; leave on for normal runs.");

            // ---- Advanced card
            CardPanel cardAdv = MakeCard(460, 346, 428, 114, "ADVANCED");
            Controls.Add(cardAdv);

            _chkMinimal = MakeCheck("Use minimal-recipe defaults", 16, 26, 240, 21);
            _chkMinimal.Checked = true;
            _chkMinimal.CheckedChanged += delegate { UpdateForcedControls(); };
            cardAdv.Controls.Add(_chkMinimal);
            _tips.SetToolTip(_chkMinimal, "Forces the three A/B-tested recipe flags: PS2X_FORCE_MENU_CONFIRM=1, PS2X_FORCE_154E10_BIT8=1, PS2X_DISABLE_CONFIRM_PATH_FIX=1.");

            _chkForceMenu = MakeCheck("Force menu confirm", 16, 48, 196, 20);
            _chkForceMenu.Checked = true;
            cardAdv.Controls.Add(_chkForceMenu);
            _tips.SetToolTip(_chkForceMenu, "PS2X_FORCE_MENU_CONFIRM=1");

            _chkForce154 = MakeCheck("Force 154E10 bit8", 16, 69, 196, 20);
            _chkForce154.Checked = true;
            cardAdv.Controls.Add(_chkForce154);
            _tips.SetToolTip(_chkForce154, "PS2X_FORCE_154E10_BIT8=1");

            _chkDisableFix = MakeCheck("Disable confirm-path fix", 16, 90, 196, 20);
            _chkDisableFix.Checked = true;
            cardAdv.Controls.Add(_chkDisableFix);
            _tips.SetToolTip(_chkDisableFix, "PS2X_DISABLE_CONFIRM_PATH_FIX=1");

            _chkSceneWatch = MakeCheck("Scene watch", 224, 48, 190, 20);
            cardAdv.Controls.Add(_chkSceneWatch);
            _tips.SetToolTip(_chkSceneWatch, "PS2X_SCENE_WATCH=1 \u2014 diagnostic trace (no cost when off).");

            _chkVu1Trace = MakeCheck("VU1 trace", 224, 69, 190, 20);
            cardAdv.Controls.Add(_chkVu1Trace);
            _tips.SetToolTip(_chkVu1Trace, "PS2X_VU1_TRACE=1 \u2014 diagnostic trace (no cost when off).");

            _chkVif1Trace = MakeCheck("VIF1 trace", 224, 90, 190, 20);
            cardAdv.Controls.Add(_chkVif1Trace);
            _tips.SetToolTip(_chkVif1Trace, "PS2X_VIF1_TRACE=1 \u2014 diagnostic trace (no cost when off).");

            // ---- Log card
            CardPanel cardLog = MakeCard(12, 466, 876, 142, "LOG");
            Controls.Add(cardLog);

            _chkShowLog = MakeCheck("Show log tail", 738, 7, 124, 22);
            _chkShowLog.Checked = true;
            _chkShowLog.CheckedChanged += delegate { UpdateLogVisibility(); };
            cardLog.Controls.Add(_chkShowLog);
            _tips.SetToolTip(_chkShowLog, "Show the last 200 lines of runner stdout/stderr here. Output is always written to launcher\\logs\\run_*.out/.err.");

            _txtLog = new TextBox();
            _txtLog.Location = new Point(14, 32);
            _txtLog.Size = new Size(848, 98);
            _txtLog.Multiline = true;
            _txtLog.ReadOnly = true;
            _txtLog.ScrollBars = ScrollBars.None;
            _txtLog.BackColor = Theme.LogBg;
            _txtLog.ForeColor = Color.FromArgb(0xC7, 0xD0, 0xE0);
            _txtLog.BorderStyle = BorderStyle.None;
            _txtLog.Font = new Font("Consolas", 8.25f);
            _txtLog.WordWrap = false;
            _txtLog.TabStop = false;
            cardLog.Controls.Add(_txtLog);

            _lblLogHint = new Label();
            _lblLogHint.AutoSize = false;
            _lblLogHint.Location = new Point(14, 32);
            _lblLogHint.Size = new Size(848, 98);
            _lblLogHint.BackColor = Theme.LogBg;
            _lblLogHint.ForeColor = Theme.Muted;
            _lblLogHint.TextAlign = ContentAlignment.MiddleCenter;
            _lblLogHint.Font = new Font("Segoe UI", 9f);
            _lblLogHint.Text = "Log tail hidden \u2014 runner output still streams to launcher\\logs\\";
            _lblLogHint.Visible = false;
            cardLog.Controls.Add(_lblLogHint);

            ResumeLayout(false);
        }

        private FlatButton MakeChip(int x, int y, int w)
        {
            FlatButton b = new FlatButton();
            b.Location = new Point(x, y);
            b.Size = new Size(w, 24);
            b.Font = new Font("Segoe UI", 8.25f, FontStyle.Bold);
            b.FillColor = Theme.ChipBg;
            b.HoverColor = Theme.ChipHover;
            b.PressColor = Theme.SecondaryPress;
            b.BorderColor = Theme.CardBorder;
            b.CornerRadius = 7;
            return b;
        }

        private FlatButton MakeSecondaryButton(string text, int x, int y, int w, int h)
        {
            FlatButton b = new FlatButton();
            b.Location = new Point(x, y);
            b.Size = new Size(w, h);
            b.Text = text;
            b.Font = new Font("Segoe UI", 8.5f);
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
            l.Size = new Size(w, 20);
            l.Text = text;
            l.Font = new Font("Segoe UI", 8.5f);
            l.ForeColor = Color.FromArgb(0xB8, 0xC0, 0xD0);
            l.BackColor = Theme.Card;
            l.TextAlign = ContentAlignment.MiddleLeft;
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

        private void DetectAndLoad()
        {
            _repoRoot = FindRepoRoot();
            string defExe = Path.Combine(_repoRoot, ExeRel);
            string defElf = Path.Combine(_repoRoot, @"game\SLPM_660.73");
            string defPad = Path.Combine(_repoRoot, "pad_script_extended3.txt");

            _exePath = defExe;
            _elfPath = defElf;
            _padPath = defPad;
            _txtPadPath.Text = _padPath;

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
                _txtStatePath.Text = Get(kv, "savestate", "");

                SetComboIndex(_cboWindow, Get(kv, "window", "0"));
                _chkFullscreen.Checked = Get(kv, "fullscreen", "0") == "1";
                SetComboIndex(_cboFilter, Get(kv, "filter", "0"));
                SetComboIndex(_cboAspect, Get(kv, "aspect", "0"));
                SetComboIndex(_cboTex, Get(kv, "texfilter", "0"));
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

            UpdateForcedControls();
            UpdateLogVisibility();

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
                Bitmap bmp = LoadLogoKeyed(lp);
                if (bmp != null)
                {
                    _logo.Image = bmp;
                    break;
                }
            }
            if (_logo.Image == null) _logo.Visible = false;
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

        private static Bitmap LoadLogoKeyed(string path)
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

                    // Pre-scale once with high-quality bicubic so the header logo is crisp at 1:1.
                    int targetH = 96;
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
                lines.Add("window=" + _cboWindow.SelectedIndex.ToString());
                lines.Add("fullscreen=" + (_chkFullscreen.Checked ? "1" : "0"));
                lines.Add("filter=" + _cboFilter.SelectedIndex.ToString());
                lines.Add("aspect=" + _cboAspect.SelectedIndex.ToString());
                lines.Add("texfilter=" + _cboTex.SelectedIndex.ToString());
                lines.Add("uncapped=" + (_chkUncapped.Checked ? "1" : "0"));
                lines.Add("savestate=" + _txtStatePath.Text.Trim());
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
            UpdateChips();
        }

        private void UpdateChips()
        {
            SetChip(_chipExe, "Runner exe", _exePath, false);
            SetChip(_chipElf, "ELF SLPM_660.73", _elfPath, false);
            SetChip(_chipPad, "Pad script", _padPath, false);
            _tips.SetToolTip(_chipExe, _exePath);
            _tips.SetToolTip(_chipElf, _elfPath);
            _tips.SetToolTip(_chipPad, _padPath);
        }

        private void SetChip(FlatButton chip, string label, string path, bool isDir)
        {
            bool ok = false;
            try
            {
                if (!string.IsNullOrEmpty(path))
                    ok = isDir ? Directory.Exists(path) : File.Exists(path);
            }
            catch { }
            chip.Text = string.Format("\u25CF  {0} \u00B7 {1}", label, ok ? "OK" : "missing");
            chip.ForeColor = ok ? Theme.Ok : Theme.Bad;
            chip.Invalidate();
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
                    UpdateChips();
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
                    UpdateChips();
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
                    UpdateChips();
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
            _chkForceMenu.BackColor = Color.Transparent;
            _chkForce154.BackColor = Color.Transparent;
            _chkDisableFix.BackColor = Color.Transparent;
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

        // ------------------------------------------------------------- launch/stop

        private Dictionary<string, string> BuildEnvironment(out string error)
        {
            error = null;
            Dictionary<string, string> env = new Dictionary<string, string>();

            // Core minimal 3D recipe.
            env["PS2X_IRQ_THREAD_STACK"] = "1";
            env["PS2X_SIF_IOP_STANDIN"] = "1";
            if (_chkUncapped.Checked) env["PS2X_UNCAPPED_FPS"] = "1";
            if (!string.IsNullOrEmpty(_padPath)) env["PS2X_PAD_SCRIPT_FILE"] = _padPath;

            // Display (runtime-optional; passed unconditionally when selected).
            if (_cboWindow.SelectedIndex == 1) env["PS2X_WINDOW"] = "1280x896";
            else if (_cboWindow.SelectedIndex == 2) env["PS2X_WINDOW"] = "1920x1080";
            if (_chkFullscreen.Checked) env["PS2X_FULLSCREEN"] = "1";
            if (_cboFilter.SelectedIndex == 1) env["PS2X_FILTER"] = "linear";
            else if (_cboFilter.SelectedIndex == 2) env["PS2X_FILTER"] = "nearest";
            if (_cboAspect.SelectedIndex == 1) env["PS2X_ASPECT"] = "16:9";
            if (_cboTex.SelectedIndex == 1) env["PS2X_TEX_FILTER"] = "linear";
            else if (_cboTex.SelectedIndex == 2) env["PS2X_TEX_FILTER"] = "nearest";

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
            if (_chkSaveAtTick.Checked)
            {
                long tick;
                if (!long.TryParse(_txtSaveTick.Text.Trim(), out tick) || tick <= 0)
                {
                    error = "Save tick must be a positive integer (EE VSync tick, e.g. 200000).";
                    return null;
                }
                if (statePath.Length == 0)
                    statePath = Path.Combine(_launcherDir, string.Format("savestate_{0}.bin", tick));
                try
                {
                    string dir = Path.GetDirectoryName(statePath);
                    if (!string.IsNullOrEmpty(dir) && !Directory.Exists(dir)) Directory.CreateDirectory(dir);
                }
                catch (Exception ex)
                {
                    error = "Cannot create savestate folder: " + ex.Message;
                    return null;
                }
                env["PS2X_SAVE_STATE_AT_TICK"] = tick.ToString();
                env["PS2X_SAVE_STATE_PATH"] = statePath;
                env["PS2X_SAVE_STATE_EXIT"] = "1";
            }
            if (_chkLoadState.Checked)
            {
                if (statePath.Length == 0)
                {
                    error = "Load savestate is checked but no savestate .bin path was chosen.";
                    return null;
                }
                if (!File.Exists(statePath))
                {
                    error = "Savestate file not found:\r\n" + statePath;
                    return null;
                }
                env["PS2X_LOAD_STATE"] = statePath;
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
                    "\r\n\r\nBuild the recompiled game first (tools\\build_game.bat) or click the Runner exe chip in the header to locate it.",
                    AppTitle, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            if (string.IsNullOrEmpty(_elfPath) || !File.Exists(_elfPath))
            {
                MessageBox.Show(this,
                    "Game ELF not found:\r\n" + (_elfPath ?? "(not set)") +
                    "\r\n\r\nExtract SLPM_660.73 into the game folder or click the ELF chip in the header.",
                    AppTitle, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            if (string.IsNullOrEmpty(_padPath) || !File.Exists(_padPath))
            {
                MessageBox.Show(this,
                    "Pad script not found:\r\n" + (_padPath ?? "(not set)") +
                    "\r\n\r\nThe minimal 3D recipe needs pad_script_extended3.txt. Click the Pad script chip or browse in the INPUT card.",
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
            Dictionary<string, string> env = BuildEnvironment(out error);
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
            psi.RedirectStandardInput = false;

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

                _btnLaunch.Enabled = false;
                _btnStop.Enabled = true;
                SetStatus("\u25CF  Running \u00B7 00:00:00", Theme.Accent);
            }
            catch (Exception ex)
            {
                CloseWriters();
                _running = false;
                _proc = null;
                _btnLaunch.Enabled = true;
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
            _btnLaunch.Enabled = true;
            _btnStop.Enabled = false;
            SetStatus(string.Format("\u25CF  Exited (code {0}) \u00B7 {1}", code, FormatElapsed(_sw.Elapsed)),
                code == 0 ? Theme.Ok : Theme.Bad);
            AppendIncoming(string.Format("--- process exited with code {0} after {1} ---", code, FormatElapsed(_sw.Elapsed)), false);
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
            try
            {
                lock (_logLock) { }
                CloseWriters();
            }
            catch { }
        }
    }

    internal static class Program
    {
        [STAThread]
        private static void Main()
        {
            try { SetProcessDPIAware(); } catch { }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm());
        }

        [DllImport("user32.dll")]
        private static extern bool SetProcessDPIAware();
    }
}
